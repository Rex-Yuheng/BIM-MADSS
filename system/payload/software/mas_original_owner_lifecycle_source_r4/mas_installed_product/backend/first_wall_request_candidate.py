"""Closed first-wall request/read-packet DATA; this module grants no authority.

A qualified original Root boundary and independent continuity must already hold.
The read validator consumes no capture/release input and invokes no ENV or Store.
"""
import hashlib
import json
import math
import re

MAX_REQUEST_BYTES = 32768  # Historical planning observation, not a permission gate.
SCOPE_KEYS = ("case_id", "mode_session_id", "component_id", "mode_id", "path_id")
OWNER_REQUEST_SCHEMA = "mas-first-wall-owner-request/0.1-source-proposed"
READ_REQUEST_SCHEMA = "mas-first-wall-result-read-source-candidate/0.1"
READ_PACKET_SCHEMA = "mas-first-wall-persisted-result-read-packet/0.1-source-proposed"


class FirstWallRequestDataRefusal(ValueError):
    pass


def need(condition, code):
    if not condition:
        raise FirstWallRequestDataRefusal(code)


def closed(value, keys, subject):
    need(type(value) is dict and set(value) == set(keys), "CLOSED_FIELDS:" + subject)


def text(value, subject):
    need(type(value) is str and 0 < len(value) and value.strip() == value
         and not any(ord(c) < 32 for c in value) and value.casefold() != "latest",
         "EXACT_TEXT:" + subject)


def digest(value, subject):
    need(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
         "EXACT_SHA256:" + subject)


def _resource_unavailable(error, subject):
    refusal = FirstWallRequestDataRefusal("RESOURCE_UNAVAILABLE:" + subject + ":" + type(error).__name__)
    refusal.original_error = error
    return refusal


def _integer_conversion_unavailable(error):
    # Report an actual local CPython conversion failure; never change globals.
    message = str(error)
    return type(error) is ValueError and message.startswith("Exceeds the limit (") and "for integer string conversion" in message


def _tree(value, depth=0, budget=None):
    # Existing numbers are planning observations, never acceptance ceilings.
    # Keep the actual node counter and traverse complete DATA without recursion.
    if budget is None:
        budget = [0]
    try:
        stack = [(iter((value,)), depth, None)]
        active = set()
        while stack:
            iterator, current_depth, owner = stack[-1]
            try:
                item = next(iterator)
            except StopIteration:
                stack.pop()
                if owner is not None:
                    active.remove(owner)
                continue
            budget[0] += 1
            kind = type(item)
            if kind is dict or kind is list:
                marker = id(item)
                need(marker not in active, "CYCLIC_JSON_DATA")
                if kind is dict:
                    need(all(type(k) is str for k in item), "JSON_KEYS")
                    children = iter(item.values())
                else:
                    children = iter(item)
                active.add(marker)
                stack.append((children, current_depth + 1, marker))
            elif kind is str or kind is int:
                pass
            elif kind is float:
                need(math.isfinite(item), "NONFINITE_JSON")
            else:
                need(kind in (bool, type(None)), "BUILTIN_JSON_DATA")
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "data_tree") from error


def canonical(value):
    _tree(value)
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False,
                          separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "canonical") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "canonical_integer_conversion") from error


def sha(raw):
    need(type(raw) is bytes, "BUILTIN_BYTES")
    return hashlib.sha256(raw).hexdigest()


def _pairs(items):
    out = {}
    for key, value in items:
        need(key not in out, "DUPLICATE_JSON_KEY")
        out[key] = value
    return out


def _constant(value):
    raise FirstWallRequestDataRefusal("NONSTANDARD_JSON_NUMBER")


def parse_raw(raw):
    need(type(raw) is bytes and 0 < len(raw), "FINITE_BUILTIN_REQUEST_BYTES")
    try:
        value = json.loads(raw.decode("utf-8", errors="strict"),
                           object_pairs_hook=_pairs, parse_constant=_constant)
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "request_decode") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "request_integer_conversion") from error
    _tree(value)
    need(type(value) is dict, "JSON_OBJECT_REQUIRED")
    return value


def validate_scope_source(scope):
    closed(scope, SCOPE_KEYS, "scope")
    for key, item in scope.items():
        text(item, key)
    need(scope["mode_id"] == "material_mode" and scope["path_id"] == "Path_A",
         "FIRST_WALL_MODE_PATH")
    return scope


def validate_first_wall_owner_request_source(request_raw):
    value = parse_raw(request_raw)
    closed(value, ("schema_version", "request_id", "operation_id", "scope"), "owner_request")
    need(value["schema_version"] == OWNER_REQUEST_SCHEMA, "OWNER_REQUEST_SCHEMA")
    text(value["request_id"], "request_id")
    text(value["operation_id"], "operation_id")
    validate_scope_source(value["scope"])
    return value


def validate_first_wall_result_read_request_source(request_raw):
    value = parse_raw(request_raw)
    closed(value, ("schema_version", "result_id", "result_sha256", "scope"), "read_request")
    need(value["schema_version"] == READ_REQUEST_SCHEMA, "RESULT_READ_SCHEMA")
    text(value["result_id"], "result_id")
    digest(value["result_sha256"], "result_sha256")
    validate_scope_source(value["scope"])
    return value


def validate_first_wall_persisted_result_read_packet_source(
        packet_raw, *, request_raw, expected_store_id, expected_namespace_id):
    """Pure exact identity joins; never a continuity/Origin qualification."""
    request = validate_first_wall_result_read_request_source(request_raw)
    packet = parse_raw(packet_raw)
    closed(packet, ("schema_version", "request_sha256", "result_id", "result_sha256",
                   "scope", "store_id", "namespace_id"), "read_packet")
    need(packet["schema_version"] == READ_PACKET_SCHEMA, "PERSISTED_READ_PACKET_SCHEMA")
    digest(packet["request_sha256"], "request_sha256")
    digest(packet["result_sha256"], "result_sha256")
    for key in ("result_id", "store_id", "namespace_id"):
        text(packet[key], key)
    validate_scope_source(packet["scope"])
    need(packet["request_sha256"] == sha(request_raw) and
         packet["result_id"] == request["result_id"] and
         packet["result_sha256"] == request["result_sha256"] and
         packet["scope"] == request["scope"] and
         packet["store_id"] == expected_store_id and
         packet["namespace_id"] == expected_namespace_id,
         "EXACT_ORIGINAL_PERSISTED_READ_JOIN")
    return request


def raw_map_snapshot(value, subject):
    need(type(value) is dict and all(type(k) is str and k and type(v) is bytes
         for k, v in value.items()), "EXACT_RAW_MAP:" + subject)
    return dict(value)

