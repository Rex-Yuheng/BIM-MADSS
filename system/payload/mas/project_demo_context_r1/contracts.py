"""Closed input grammar shared by HTTP and the serial original owner."""
from __future__ import annotations
import copy
import hashlib
import json
import re
from regional_project_context_r1 import DemoProjectContext

CONTEXT_SCHEMA = "mas-project-context-demo/2.0"
READ_SCHEMA = "mas-project-context-demo-read/2.0"
LEGACY_READ_SCHEMA = "mas-project-context-demo-read/1.0"
SAVE_SCHEMA = "mas-project-context-demo-save/2.0"
NO_EFFECTS = {"ENV_called": False, "ECO_called": False, "Host_called": False,
    "LLM_called": False, "Start_B_started": False, "Store_written": False,
    "new_Store_constructors": 0}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def document(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "DEMO_CONTEXT_DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=pairs,
                       parse_constant=lambda _: need(False, "DEMO_CONTEXT_NONFINITE_JSON"))
    canonical(value)
    return value


def command(raw):
    value = document(raw) if type(raw) is bytes else copy.deepcopy(raw)
    need(type(value) is dict and set(value) == {"schema_version", "request_id",
        "expected_context_revision_id", "context", "regional_price_selection"}
        and value["schema_version"] == SAVE_SCHEMA, "DEMO_CONTEXT_CLOSED_SAVE_COMMAND_REQUIRED")
    need(type(value["request_id"]) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", value["request_id"]),
         "DEMO_CONTEXT_REQUEST_ID_REQUIRED")
    expected = value["expected_context_revision_id"]
    need(expected is None or type(expected) is str and re.fullmatch(r"project-context:sha256:[0-9a-f]{64}", expected),
         "DEMO_CONTEXT_EXACT_PREDECESSOR_REQUIRED")
    value["context"] = DemoProjectContext.model_validate(value["context"]).model_dump()
    selection = value["regional_price_selection"]
    need(selection is None or type(selection) is dict and set(selection) == {"state_name", "coarse_state_estimate_explicitly_selected"}
         and type(selection["state_name"]) is str and 0 < len(selection["state_name"]) <= 100
         and selection["coarse_state_estimate_explicitly_selected"] is True, "DEMO_CONTEXT_EXPLICIT_STATE_SELECTION_REQUIRED")
    return value


def unavailable(reason):
    return {"schema_version": READ_SCHEMA, "status": "unavailable", "reason": reason,
        "context": None, "context_id": None, "context_revision_id": None, "complete": False,
        "missing_fields": [], "files": [], "scientific_ready": False,
        "read_starts_calculation": False, "original_store_persisted": False,
        "year_price_index": {"status": "future_extension", "required_for_demo": False, "execution_enabled": False},
        "effects": dict(NO_EFFECTS)}
