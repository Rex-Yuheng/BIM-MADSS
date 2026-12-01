"""Continue one original serial read; retained intents are not saved proofs."""
import hashlib
import json
import os
from pathlib import Path
import time
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


class CanonicalReadUnavailable(ValueError):
    def __init__(self, reason, intent=None):
        self.intent = intent
        super().__init__(reason)


def _exchange(endpoint, command=None):
    request = Request(endpoint, data=None if command is None else _canonical(command),
        method="GET" if command is None else "POST", headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read())
    except HTTPError as error:
        value = json.loads(error.read())
        raise CanonicalReadUnavailable(value.get("reason", "CANONICAL_BINDING_READ_UNAVAILABLE")) from error


def _endpoint(endpoint):
    if not endpoint.startswith("http://127.0.0.1:") or not endpoint.endswith("/canonical-material-bindings/read"):
        raise ValueError("SELECTED_ORIGINAL_LOCAL_OWNER_BINDING_ENDPOINT_REQUIRED")


def _intent(command, *, endpoint, intent_path, operation_id):
    digest = hashlib.sha256(_canonical(command)).hexdigest()
    path = None if intent_path is None else Path(intent_path)
    if path is not None and path.exists():
        before = path.lstat()
        if path.is_symlink() or getattr(before, "st_file_attributes", 0) & 0x400 or before.st_nlink != 1:
            raise ValueError("CANONICAL_BINDING_NATIVE_INTENT_ORDINARY_FILE_REQUIRED")
        with path.open("rb") as stream:
            raw = stream.read()
            held = os.fstat(stream.fileno())
        identity = lambda state: (state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns)
        if identity(before) != identity(held) or identity(before) != identity(path.stat()):
            raise ValueError("CANONICAL_BINDING_NATIVE_INTENT_CHANGED")
        value = json.loads(raw)
        if (value.get("schema_version") != "mas-canonical-binding-native-read-intent/1.0"
                or value.get("command_sha256") != digest or value.get("operation_id") != operation_id
                or value.get("owner_endpoint") != endpoint):
            raise ValueError("CANONICAL_BINDING_NATIVE_INTENT_COMMAND_CONFLICT")
        return value, False
    _, owner = _exchange(endpoint)
    if (owner.get("schema_version") != "mas-canonical-binding-read-owner/1.0"
            or type(owner.get("transport_instance_id")) is not str):
        raise ValueError("CANONICAL_BINDING_ORIGINAL_OWNER_IDENTITY_REQUIRED")
    value = {"schema_version": "mas-canonical-binding-native-read-intent/1.0",
        "operation_id": operation_id, "command_sha256": digest, "owner_endpoint": endpoint,
        "request_id": "canonical-binding-read-" + hashlib.sha256((operation_id + digest).encode("utf-8")).hexdigest(),
        "transport_instance_id": owner["transport_instance_id"], "read_command": command,
        "proof_cached": False, "model_or_Store_write": False}
    if path is not None:
        # The original native outputs directory is selected and held by bootstrap.
        # Persist before the sole submission, including an uncertain disconnect.
        with path.open("xb") as output:
            raw = _canonical(value) + b"\n"
            if output.write(raw) != len(raw):
                raise OSError("CANONICAL_BINDING_NATIVE_INTENT_SHORT_WRITE")
            output.flush()
            os.fsync(output.fileno())
    return value, True


def _command(plan):
    bindings = plan.get("source_bindings", plan.get("qualified_bindings"))
    if not plan.get("assessment_scope") or not bindings:
        raise ValueError("CANONICAL_SCOPE_AND_EXACT_SOURCE_BINDINGS_REQUIRED")
    unique = {}
    for binding in bindings:
        unique[json.dumps(binding["library_identity"], sort_keys=True)] = binding
    command = {"assessment_scope": plan["assessment_scope"], "source_bindings": list(unique.values())}
    return command


def command_hash(plan):
    return hashlib.sha256(_canonical(_command(plan))).hexdigest()


def guard_plan(plan, *, owner_endpoint, intent_path=None, operation_id=None, replay=None):
    _endpoint(owner_endpoint)
    command = _command(plan)
    # Unpersisted synchronous callers remain fresh explicit reads. Native callers
    # supply their existing control/output identity and retained intent location.
    operation_id = uuid.uuid4().hex if operation_id is None else operation_id
    intent = None
    try:
        intent, created = _intent(command, endpoint=owner_endpoint, intent_path=intent_path, operation_id=operation_id)
        base = {**command, "request_id": intent["request_id"], "transport_instance_id": intent["transport_instance_id"]}
        if replay is not None:
            replay()
        if created:
            _exchange(owner_endpoint, {**base, "action": "submit"})
        consumption = uuid.uuid4().hex
        while True:
            status, value = _exchange(owner_endpoint, {**base, "action": "continue", "consumption_id": consumption})
            if status != 202:
                break
            if (value.get("schema_version") != "mas-canonical-binding-read-continuation/1.0"
                    or value.get("request_id") != base["request_id"]
                    or value.get("transport_instance_id") != base["transport_instance_id"]):
                raise ValueError("CANONICAL_BINDING_CONTINUATION_IDENTITY_CHANGED")
            time.sleep(0.25)
        if value.get("schema_version") != "mas-canonical-native-binding-read/1.0" or value.get("assessment_scope") != command["assessment_scope"]:
            raise ValueError("ORIGINAL_CANONICAL_POOL_READ_SCOPE_CHANGED")
        keys = ("library_identity", "canonical_slot_id", "imported_record_ref", "qualified_Use_ref")
        wanted = [{key: binding[key] for key in keys} for binding in command["source_bindings"]]
        actual = [{key: binding[key] for key in keys} for binding in value.get("checked_bindings", [])]
        if actual != wanted or not value.get("pool_id"):
            raise ValueError("ORIGINAL_CANONICAL_POOL_READ_BINDINGS_CHANGED")
        if replay is not None:
            replay()
        if intent_path is None:
            _exchange(owner_endpoint, {**base, "action": "release"})
        return value
    except CanonicalReadUnavailable as error:
        error.intent = intent
        raise
    except (URLError, TimeoutError, OSError) as error:
        raise CanonicalReadUnavailable("CANONICAL_BINDING_ORIGINAL_READ_RESPONSE_UNAVAILABLE_CONTINUE_EXACT_INTENT", intent) from error


def release_read(*, owner_endpoint, intent_path):
    """Release proof bytes only after the original native receipt is durable."""
    _endpoint(owner_endpoint)
    intent = json.loads(Path(intent_path).read_bytes())
    command = {**intent["read_command"], "request_id": intent["request_id"],
               "transport_instance_id": intent["transport_instance_id"], "action": "release"}
    return _exchange(owner_endpoint, command)[1]
