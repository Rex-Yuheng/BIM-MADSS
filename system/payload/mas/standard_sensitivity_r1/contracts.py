"""Closed request grammar for standard IDs, versions and original bindings."""
from __future__ import annotations

import copy
import hashlib
import json
import re

SELECTION = "mas-standard-sensitivity-selection/1.0"
COMMAND = "mas-standard-sensitivity-command/1.0"
METHOD = "mas-primary-kg300-maintenance-nominal-0p1-50y/1.0"
PLAN = "mas-primary-kg300-maintenance-plan/1.0"
FIXED_METHOD = "mas-primary-fixed-initial-install-scaffold-maintenance-nominal-0p1-50y/2.0"
FIXED_BASIS = "fixed_initial_material_installation_plus_construction_scaffolding_net"
REGIONAL_METHOD = "mas-primary-fixed-initial-install-scaffold-maintenance-regional-nominal-0p1-50y/3.0"
RELATIVE_METHOD = "mas-primary-fixed-initial-install-scaffold-maintenance-regional-relative-0p1-50y/4.0"


class SensitivityRefusal(ValueError):
    pass


def need(condition, code):
    if not condition:
        raise SensitivityRefusal(code)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        allow_nan=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def text(value, code):
    need(type(value) is str and bool(value.strip()), code)
    return value


def pin(value):
    need(type(value) is dict and set(value) == {"record_id", "bytes", "sha256"},
         "SENSITIVITY_EXACT_OWNER_RECORD_PIN_REQUIRED")
    text(value["record_id"], "SENSITIVITY_EXACT_OWNER_RECORD_PIN_REQUIRED")
    need(type(value["bytes"]) is int and value["bytes"] > 0 and
         type(value["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
         "SENSITIVITY_EXACT_OWNER_RECORD_PIN_REQUIRED")
    return copy.deepcopy(value)


def owner_scope(value):
    keys = {"mode_id", "mode_session_id", "project_id", "object_id"}
    need(type(value) is dict and set(value) == keys,
         "SENSITIVITY_EXACT_ORIGINAL_OWNER_SCOPE_REQUIRED")
    need(value["mode_id"] == "material_mode", "SENSITIVITY_MATERIAL_MODE_SCOPE_REQUIRED")
    for name in keys:
        text(value[name], "SENSITIVITY_EXACT_ORIGINAL_OWNER_SCOPE_REQUIRED")
    return copy.deepcopy(value)


def request(value, *, command=False):
    keys = {"schema_version", "profile_id", "profile_version", "baseline_ref", "frozen_input_ref", "owner_scope"}
    if command:
        keys |= {"action", "request_id"}
    need(type(value) is dict and set(value) == keys,
         "SENSITIVITY_STANDARD_ID_ONLY_NO_NUMERIC_OVERRIDE")
    need(value["schema_version"] == (COMMAND if command else SELECTION),
         "SENSITIVITY_REQUEST_SCHEMA_MISMATCH")
    for name in ("profile_id", "profile_version"):
        text(value[name], "SENSITIVITY_EXACT_PROFILE_ID_AND_VERSION_REQUIRED")
    pin(value["baseline_ref"])
    pin(value["frozen_input_ref"])
    owner_scope(value["owner_scope"])
    if command:
        need(value["action"] == "run_standard_sensitivity", "SENSITIVITY_EXPLICIT_TRIGGER_REQUIRED")
        text(value["request_id"], "SENSITIVITY_ORIGINAL_REQUEST_ID_REQUIRED")
    return copy.deepcopy(value)


def unavailable(code, *, missing=()):
    return {"status": "unavailable", "reason": code, "missing_qualification": list(missing),
        "calculation_started": False, "Store_called": False, "Host_called": False,
        "LLM_called": False, "formal_search_enabled": False, "qualification_created": False}
