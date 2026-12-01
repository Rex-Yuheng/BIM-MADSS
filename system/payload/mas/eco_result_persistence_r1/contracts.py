"""Exact-byte contracts for historical ECO observations, never cost engines."""
from __future__ import annotations

import base64
import hashlib
import json
import re

COMMAND_SCHEMA = "mas-original-store-eco-save-command/1.0"
RECORD_SCHEMA = "mas-original-store-eco-result-record/1.0"
READ_SCHEMA = "mas-original-store-eco-result-read/1.0"
ADMISSION_SCHEMA = "structure-exact-eco-result-persistence-admission/1.0"
DELIVERY_SCHEMA = "structure-exact-eco-result-persistence-delivery/1.0"
ACCEPTANCE_SCHEMA = "mas-exact-root-eco-result-persistence-acceptance/1.0"
RESULT_SCHEMA = "mas-eco-project-cost-execution/0.1-source"
SAVE_OPERATION = "save_original_eco_observation"
READ_OPERATION = "read_original_eco_observation"
_HEX = re.compile(r"[a-f0-9]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9_.:-]{1,160}\Z")


class ECOPersistenceError(ValueError):
    pass


def need(condition, reason):
    if not condition:
        raise ECOPersistenceError(reason)


def sha(raw):
    need(type(raw) is bytes, "ECO_PERSISTENCE_EXACT_BYTES_REQUIRED")
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True,
                          allow_nan=False, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise ECOPersistenceError("ECO_PERSISTENCE_FINITE_JSON_REQUIRED") from error


def document(raw):
    need(type(raw) is bytes and bool(raw), "ECO_PERSISTENCE_EXACT_BYTES_REQUIRED")
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "ECO_PERSISTENCE_DUPLICATE_JSON_FIELD")
            result[key] = value
        return result
    def reject(_):
        raise ECOPersistenceError("ECO_PERSISTENCE_FINITE_JSON_REQUIRED")
    try:
        value = json.loads(raw.decode("utf-8", errors="strict"),
                           object_pairs_hook=pairs, parse_constant=reject)
        canonical(value)
        return value
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ECOPersistenceError("ECO_PERSISTENCE_STRICT_UTF8_JSON_REQUIRED") from error


def digest(value):
    need(type(value) is str and bool(_HEX.fullmatch(value)), "ECO_PERSISTENCE_EXACT_SHA256_REQUIRED")
    return value


def command(raw):
    value = document(raw)
    need(type(value) is dict and set(value) ==
         {"request_id", "expected_freeze_id", "expected_result_sha256"},
         "ECO_PERSISTENCE_CLOSED_COMMAND_REQUIRED")
    need(type(value["request_id"]) is str and bool(_ID.fullmatch(value["request_id"])),
         "ECO_PERSISTENCE_REQUEST_ID_REQUIRED")
    digest(value["expected_freeze_id"])
    digest(value["expected_result_sha256"])
    return value


def no_fixture(value):
    if type(value) is dict:
        for key, item in value.items():
            if key in ("fixture_only", "test_only", "synthetic_fixture", "is_fixture"):
                need(item is False, "ECO_PERSISTENCE_FIXTURE_PROMOTION_FORBIDDEN")
            no_fixture(item)
    elif type(value) is list:
        for item in value:
            no_fixture(item)


def b64(raw):
    need(type(raw) is bytes, "ECO_PERSISTENCE_EXACT_BYTES_REQUIRED")
    return base64.b64encode(raw).decode("ascii")


def unb64(value):
    need(type(value) is str, "ECO_PERSISTENCE_BASE64_REQUIRED")
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, UnicodeError) as error:
        raise ECOPersistenceError("ECO_PERSISTENCE_BASE64_REQUIRED") from error
    need(b64(raw) == value, "ECO_PERSISTENCE_CANONICAL_BASE64_REQUIRED")
    return raw


def result_identity(result_raw, context_raw, *, fixture_only):
    """Inspect identities and flags without evaluating or rounding a cost."""
    result, context = document(result_raw), document(context_raw)
    need(type(result) is dict and result.get("schema_version") == RESULT_SCHEMA,
         "ECO_PERSISTENCE_ORIGINAL_RESULT_SCHEMA_REQUIRED")
    need(type(context) is dict and context.get("status") == "ready" and
         context.get("complete") is True and type(context.get("context")) is dict,
         "ECO_PERSISTENCE_EXACT_PROJECT_CONTEXT_REQUIRED")
    context_id = "project-context-sha256:" + sha(canonical(context["context"]))
    need(context.get("context_id") == context_id and result.get("project_context") == context["context"] and
         all(result.get(key) == context_id for key in
             ("project_context_id", "current_project_context_id", "observed_project_context_id")) and
         result.get("context_matches_current") is True,
         "ECO_PERSISTENCE_PROJECT_CONTEXT_MISMATCH")
    need(result.get("fixture_only") is fixture_only,
         "ECO_PERSISTENCE_FIXTURE_STATE_MISMATCH")
    need(type(result.get("run_id")) is str and bool(_ID.fullmatch(result["run_id"])) and
         type(result.get("observed_at")) is str and bool(result["observed_at"]),
         "ECO_PERSISTENCE_ORIGINAL_RUN_IDENTITY_REQUIRED")
    need(result.get("scientific_ready") is False and result.get("result_sealed") is False and
         result.get("claim_ceiling") == "scoped_wall_service_cost_plan_not_building_LCC_or_selection",
         "ECO_PERSISTENCE_OBSERVATION_CLAIM_CEILING_REQUIRED")
    if not fixture_only:
        no_fixture(result)
        need(result.get("normal_owner_entry_invoked") is True and result.get("fixture_entry_invoked") is False and
             result.get("current_project_binding_verified") is True and
             result.get("consumer_attempts", {}).get("project_cost_owner", {}).get("current_owner_binding_verified") is True,
             "ECO_PERSISTENCE_ORIGINAL_QUALIFIED_OBSERVATION_REQUIRED")
    return {"run_id": result["run_id"], "observed_at": result["observed_at"],
            "project_context_id": context_id, "project_context": context["context"],
            "result_status": result.get("status"), "claim_ceiling": result["claim_ceiling"]}


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def effects(*, record=False, run=False, operation=False, read_only=True, store_accessed=False):
    return {"read_only": read_only, "request_triggers_owner_read": False,
            "Store_constructor_calls": 0, "new_sqlite_connections": 0,
            "Store_called": store_accessed, "Store_opened": False,
            "existing_original_connection_used": store_accessed,
            "Store_written": record or run or operation,
            "result_record_created": record, "run_binding_record_created": run,
            "operation_record_created": operation,
            "row_writes": int(record) + int(run) + int(operation),
            "ECO_called": False, "ENV_called": False, "Host_called": False,
            "Start_B_started": False, "formal_search_enabled": False, "LLM_called": False,
            "scientific_admission_created": False, "new_signature_created": False}
