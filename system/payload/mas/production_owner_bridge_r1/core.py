"""Closed Source DTO primitives. No domain arithmetic, database or Host API."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re

RUNTIME_RELATIVE = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
ROOT_THREAD = "01a1231f-0068-7a00-b17e-4a00e7dd78ff"
OBSERVATION_SCHEMA = "mas-seven-role-owner-observation/0.1-source-candidate"
NO_EFFECTS = {"ENV_called": False, "ECO_called": False, "Store_constructed": False,
    "Store_written": False, "Host_called": False, "Start_B_started": False,
    "formal_search_enabled": False, "LLM_called": False, "authority_activated": False}


class Refusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(value, code):
    if not value:
        raise Refusal(code)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def document(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "OWNER_BRIDGE_DUPLICATE_JSON_KEY")
            value[key] = item
        return value
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(Refusal("OWNER_BRIDGE_FINITE_JSON_REQUIRED")))
    need(type(value) is dict, "OWNER_BRIDGE_JSON_OBJECT_REQUIRED")
    return value


def workspace():
    location = Path(__file__).resolve()
    if location.parents[2].name == "source":
        root = location.parents[6]
    else:
        root = location.parents[5]
    need((root / RUNTIME_RELATIVE / "mas/business_read_tools_thickness_r17.py").is_file(),
         "OWNER_BRIDGE_FIXED_INSTALLED_RUNTIME_REQUIRED")
    return root


def unavailable(reason, *, unit=None, **extra):
    return {"status": "unavailable", "reason": reason, "value_lexeme": None,
        "unit": unit, "result_ref": None, **extra}


def copy_fields(value, names):
    return {name: copy.deepcopy(value.get(name)) for name in names}


def wall_id(value):
    need(type(value) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", value),
         "OWNER_BRIDGE_EXACT_WALL_ID_REQUIRED")
    return value


def hash_value(value):
    need(type(value) is str and re.fullmatch(r"[a-f0-9]{64}", value), "OWNER_BRIDGE_SHA256_REQUIRED")
    return value


def read_effects(value):
    need(type(value) is dict and value.get("read_only") is True and
         value.get("request_triggers_owner_read") is False and all(value.get(key) is False for key in
         ("ENV_called", "ECO_called", "Host_called", "Store_written", "LLM_called", "Start_B_started")),
         "OWNER_BRIDGE_PUBLISHED_READ_EFFECT_BOUNDARY")
