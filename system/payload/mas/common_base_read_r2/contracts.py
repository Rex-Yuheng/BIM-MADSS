"""Thin immutable packaging of unchanged original records, not new evidence.

These are Source schemas for an owning COL issuance and Root scoped read
admission. Their presence neither publishes a release nor admits a calculation.
The earlier r1 fixture-only proposal remains unchanged.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from jsonschema import Draft202012Validator

MANIFEST = "construction-material-mode-common-base-manifest/1.0"
INDEX = "construction-material-mode-common-base-index/1.0"
MEMBER = "construction-material-mode-common-base-member/1.0"
VIEW = "mas-common-base-retained-field-view/1.0-source"
EPOCH = "mas-framework-contract-epoch/1.0"
FIELDS = ("identity", "physical", "environment", "service_life",
          "initial_installed_service_cost", "social")
FACET_NAMES = {"physical": "physical", "environment": "environment",
    "service_life": "service_life", "initial_installed_service_cost": "initial_cost",
    "social": "social"}
ENV_KEYS = ("source_manifest", "source_index", "source_member",
            "source_payload", "source_profile")
SOURCE_KEYS = ENV_KEYS + ("installed_service_cost_manifest",
    "installed_service_cost_index", "installed_service_cost_member")
IDENTITY_KEYS = ("package_family", "mode_id", "package_id", "package_version",
                 "release_id", "database_version")
NO_EFFECTS = {"ENV_called": False, "ECO_called": False, "SOC_called": False,
    "Store_opened": False, "Store_written": False, "Host_called": False,
    "Agent_called": False, "LLM_called": False, "Start_B_started": False}


class CommonBaseReadError(ValueError):
    def __init__(self, code):
        self.code = self.reason_code = code
        super().__init__(code)


def need(condition, code):
    if not condition:
        raise CommonBaseReadError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def strict(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "COMMON_BASE_DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_float=str,
            parse_constant=lambda _: (_ for _ in ()).throw(
                CommonBaseReadError("COMMON_BASE_NONFINITE_JSON")))
        need(type(result) is dict, "COMMON_BASE_JSON_OBJECT_REQUIRED")
        canonical(result)
        return result
    except (UnicodeError, json.JSONDecodeError, TypeError) as error:
        raise CommonBaseReadError("COMMON_BASE_VALID_JSON_BYTES_REQUIRED") from error


def closed(properties, required=None):
    return {"type": "object", "properties": properties,
        "required": list(properties) if required is None else list(required),
        "additionalProperties": False}


def text():
    return {"type": "string", "minLength": 1}


def pin_schema():
    return closed({"path": text(), "bytes": {"type": "integer", "minimum": 1},
        "sha256": {"type": "string", "pattern": "^[a-f0-9]{64}$"}})


def root_schema():
    raw = Path(__file__).with_name("material_mode_common_base_v1.schema.json").read_bytes()
    need(pin(raw) == {"bytes": 10774,
        "sha256": "3ac24136f71a43a429952699cb888a15b1a5db63d1d7b6b6db46ca360929a1b2"},
        "COMMON_BASE_EXACT_ROOT_SCHEMA_SOURCE_REQUIRED")
    return strict(raw)


def _root_definition(name):
    source = root_schema()
    return {"$schema": source["$schema"], "$defs": source["$defs"],
            "$ref": "#/$defs/" + name}


def manifest_schema():
    return _root_definition("manifest")


def index_schema():
    return _root_definition("index")


def member_schema():
    return _root_definition("member")


def binding_schema():
    return closed({"package_family": {"const": "material_mode_common_base_source_package"},
        "mode_id": {"const": "material_mode"}, "package_id": text(),
        "package_version": text(), "release_id": text(), "database_version": text(),
        "producer_domain": {"const": "construction_options_library"},
        "producer_commit": {"type": "string", "pattern": "^[a-f0-9]{40}$"},
        "contract_epoch": {"const": EPOCH}, "namespace_relative_path": text(),
                   "manifest": pin_schema(), "index": pin_schema()})


def validate(document, schema, reason):
    need(not list(Draft202012Validator(schema).iter_errors(document)), reason)
    return document


def validate_use(consumer_use):
    validate(consumer_use, closed({"workflow_path": {"enum": ["Path_A", "Path_B"]},
        "task_id": text(), "scenario_id": text(), "use_scope_id": text()}),
        "COMMON_BASE_CLOSED_CONSUMER_USE_REQUIRED")
    return copy.deepcopy(consumer_use)


def validate_fields(fields):
    need(type(fields) in (list, tuple) and fields and
         all(type(field) is str and field in FIELDS for field in fields) and
         len(set(fields)) == len(fields), "COMMON_BASE_EXACT_FIELD_DEMAND_REQUIRED")
    return tuple(fields)


def schema_bundle():
    return {"schema_version": "mas-common-base-source-schema-bundle/1.0-source",
        "status": "source_prepared_not_issued_or_admitted", "fixture_only": False,
        "scientific_qualification_created": False,
        "manifest": manifest_schema(), "index": index_schema(),
        "member": member_schema(), "fixed_admitted_base_binding": binding_schema(),
        "consumer_use": closed({"workflow_path": {"enum": ["Path_A", "Path_B"]},
            "task_id": text(), "scenario_id": text(), "use_scope_id": text()})}
