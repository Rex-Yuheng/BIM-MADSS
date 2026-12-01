"""Explicit R5 port-origin preparation on the already-open original Owner.

This independent policy row never changes a frozen lifecycle binding. It binds
selected functions without invoking them. GET receives only a detached cached
summary; port-origin preparation is not numeric or scientific qualification.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath
import sys
import threading
from types import CodeType, FunctionType

from .admission import MaterialPipelineAdmission, need
from .journal import canonical, _document, require_hash
from .owner_core import bind_qualified_owner_core
from .diagnostic_prepare import CORE_KEYS
from lifecycle_rules_r1.borrowed import BorrowedFunction, OwnerCore


BINDING_SCHEMA = "mas-formula-port-preparation-binding/1.0"
PREPARATION_METHOD = "original-formula-port-origin-inspection/1.0"
ORIGIN_ONLY = "Origin_prepared_not_numeric_qualified"
ROW_FIELDS = frozenset({"schema_version", "preparation_id", "allowed", "method_id",
    "input_sha256", "owner_scope", "component_instance_id", "formula_api_ref",
    "formula_register_ref", "ports", "scientific_execution"})
PORT_FIELDS = frozenset({"key", "module", "symbol", "source_ref", "selection_refs"})
ECO_PIN = (20373, "e59b6841ae782ff940362e2746e66bf35d5edd7721ec4f14961ab529e89f8cdc")
EXTRA_PORTS = {
    "eco.source": ("eco_cost_execution_r7.calculations", "_source", *ECO_PIN),
    "eco.quantity": ("eco_cost_execution_r7.calculations", "_quantity", *ECO_PIN),
    "eco.line": ("eco_cost_execution_r7.calculations", "_line", *ECO_PIN),
    "eco.period_multiplier": ("eco_cost_execution_r7.calculations", "_period_multiplier", *ECO_PIN),
    "eco.rate": ("eco_cost_execution_r7.calculations", "_rate", *ECO_PIN),
    "eco.pv": ("eco_cost_execution_r7.calculations", "_pv", *ECO_PIN),
    "eco.scaffold_dimensions": ("new_model_eco_execution_r1.inputs", "_scaffold_dimensions",
        19036, "0f26f755302ff975bbe6e821293b9e095046d9f7da878066f9b466d37935985c"),
    "display.colour": ("component_heatmap", "map_component_colour",
        8344, "6f22096e678d647c0f9745df13425ccc545192610818fafbfc25bf7544eb3c57"),
    "display.aggregate": ("component_display_ranges", "aggregate_component_display_range",
        7211, "4ee5d58f7fb659c1dd675b54501616b31ffc69502ab616afe4a256cb032f2e21"),
}


def _runtime_relative():
    from production_owner_bridge_r1.core import RUNTIME_RELATIVE
    return RUNTIME_RELATIVE


def _detached(value):
    return _document(canonical(value))


def _relative(value):
    need(type(value) is str and bool(value) and "\\" not in value and ":" not in value
         and not PurePosixPath(value).is_absolute()
         and all(part not in ("", ".", "..") for part in value.split("/")),
         "FORMULA_R5_EXACT_LOGICAL_SOURCE_PATH_REQUIRED")
    return value


def _retained(authority, ref):
    need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}
         and type(ref["bytes"]) is int and ref["bytes"] > 0,
         "FORMULA_R5_EXACT_RETAINED_SOURCE_REF_REQUIRED")
    name = _relative(ref["relative_path"])
    require_hash(ref["sha256"])
    raw = authority.sources.raw.get(name)
    need(type(raw) is bytes and len(raw) == ref["bytes"] and
         hashlib.sha256(raw).hexdigest() == ref["sha256"],
         "FORMULA_R5_SOURCE_NOT_EXACTLY_RETAINED")
    return raw


def _policy_row(authority, preparation_id):
    need(type(preparation_id) is str and bool(preparation_id.strip()),
         "FORMULA_R5_EXACT_PREPARATION_ID_REQUIRED")
    rows = authority.policy.get("accepted_formula_preparations", [])
    need(type(rows) is list, "FORMULA_R5_BINDING_LIST_REQUIRED")
    selected = [row for row in rows if type(row) is dict and
                row.get("preparation_id") == preparation_id]
    need(len(selected) == 1, "FORMULA_R5_EXACT_ROOT_PREPARATION_UNBOUND")
    row = selected[0]
    need(set(row) == ROW_FIELDS and row["schema_version"] == BINDING_SCHEMA and
         row["allowed"] is True and row["method_id"] == PREPARATION_METHOD and
         row["scientific_execution"] is False, "FORMULA_R5_EXACT_ORIGIN_ONLY_BINDING_REQUIRED")
    require_hash(row["input_sha256"])
    need(type(row["owner_scope"]) is dict and type(row["component_instance_id"]) is str
         and bool(row["component_instance_id"].strip()), "FORMULA_R5_EXACT_INPUT_SCOPE_REQUIRED")
    return row


def _inspect_function(module, symbol, raw, expected_path):
    """Compare retained static CodeType with the original loaded function.

    Compiling the retained source does not execute a second module or formula.
    No function wrapper is added; a worker later receives the original callable.
    """
    expected_path = Path(expected_path)
    expected = os.path.normcase(os.path.abspath(expected_path))
    need(type(getattr(module, "__file__", None)) is str and
         os.path.normcase(os.path.abspath(module.__file__)) == expected,
         "FORMULA_R5_ORIGINAL_MODULE_ORIGIN_REQUIRED")
    function = vars(module).get(symbol)
    need(type(function) is FunctionType and function.__name__ == symbol and
         function.__globals__ is vars(module) and function.__module__ == module.__name__,
         "FORMULA_R5_ORIGINAL_SELECTED_FUNCTION_REQUIRED")
    need(os.path.normcase(os.path.abspath(function.__code__.co_filename)) == expected,
         "FORMULA_R5_SELECTED_FUNCTION_NATIVE_ORIGIN_REQUIRED")
    compiled = compile(raw, function.__code__.co_filename, "exec", dont_inherit=True,
                       optimize=sys.flags.optimize)
    codes = [item for item in compiled.co_consts if isinstance(item, CodeType)
             and item.co_name == symbol]
    need(len(codes) == 1 and function.__code__ == codes[0],
         "FORMULA_R5_SELECTED_FUNCTION_CODE_CHANGED")
    return function


def bind_qualified_formula_core(*, existing_original_entry, original_normal_loader,
                                authority, capability, preparation_id):
    """Bind the existing eight ports and exactly nine explicitly selected ports."""
    need(type(authority) is MaterialPipelineAdmission,
         "FORMULA_R5_EXACT_ORIGINAL_ADMISSION_REQUIRED")
    authority.authorize(existing_original_entry, "read_lifecycle_diagnostic", capability)
    row = _policy_row(authority, preparation_id)
    scope = existing_original_entry.project["scope"]
    need(row["owner_scope"] == scope, "FORMULA_R5_ORIGINAL_OWNER_SCOPE_CHANGED")
    old = [item for item in authority.policy.get("accepted_lifecycle_inputs", [])
           if item.get("input_sha256") == row["input_sha256"] and item.get("owner_scope") == scope]
    need(len(old) == 1 and old[0].get("component_instance_id") == row["component_instance_id"],
         "FORMULA_R5_EXISTING_FROZEN_INPUT_INSTANCE_UNBOUND")
    relative = _runtime_relative()
    for key, filename in (("formula_api_ref", "formula_paths_r5.py"),
                          ("formula_register_ref", "FORMULA_REGISTER_R5.json")):
        need(type(row[key]) is dict and
             row[key].get("relative_path") == relative + "/mas/lifecycle_rules_r1/" + filename,
             "FORMULA_R5_EXACT_API_REGISTER_PATH_REQUIRED")
        _retained(authority, row[key])
    ports = row["ports"]
    need(type(ports) is list and len(ports) == len(EXTRA_PORTS) and
         all(type(item) is dict and set(item) == PORT_FIELDS for item in ports),
         "FORMULA_R5_EXACT_SELECTED_PORT_FIELDS_REQUIRED")
    need({item["key"] for item in ports} == set(EXTRA_PORTS),
         "FORMULA_R5_FIXED_SELECTED_PORT_SET_REQUIRED")
    prepared = []
    for item in ports:
        module, symbol, size, sha = EXTRA_PORTS[item["key"]]
        logical = relative + "/mas/" + module.replace(".", "/") + ".py"
        need(item["module"] == module and item["symbol"] == symbol and
             item["source_ref"] == {"relative_path": logical, "bytes": size, "sha256": sha},
             "FORMULA_R5_FIXED_SELECTED_PORT_IDENTITY_REQUIRED")
        raw = _retained(authority, item["source_ref"])
        selections = item["selection_refs"]
        need(type(selections) is list and bool(selections), "FORMULA_R5_ORIGINAL_SELECTION_REFS_REQUIRED")
        for ref in selections:
            _retained(authority, ref)
        prepared.append((item, raw))
    base = bind_qualified_owner_core(existing_original_entry=existing_original_entry,
        original_normal_loader=original_normal_loader, authority=authority,
        capability=capability, input_sha256=row["input_sha256"])
    need(type(base) is OwnerCore, "FORMULA_R5_EXISTING_EIGHT_PORT_CORE_REQUIRED")
    bound = {key: base.port(key) for key in CORE_KEYS}
    for item, raw in prepared:
        # Internal symbols are explicitly selected here, never disguised as a
        # public-export loader API. The original retained Owner loads the module.
        module = authority.original.port._module(item["module"])
        expected = authority.root / item["source_ref"]["relative_path"]
        function = _inspect_function(module, item["symbol"], raw, expected)
        bound[item["key"]] = BorrowedFunction(function, item["module"], item["symbol"],
            _detached(item["source_ref"]), tuple(_detached(item["selection_refs"])))
    authority.replay()
    return OwnerCore(bound)


def _unavailable(preparation_id, error):
    return {"preparation_id": preparation_id, "status": "typed_unavailable",
            "reason": str(getattr(error, "code", None) or error), "available_ports": [],
            "missing_port_keys": list(CORE_KEYS) + list(EXTRA_PORTS)}


def prepare_formula_capabilities(service):
    """Explicit Owner-thread preparation once; an absent policy is a byte no-op."""
    authority = service.pipeline_authority
    policy = getattr(authority, "policy", None)
    rows = policy.get("accepted_formula_preparations") if type(policy) is dict else None
    if rows is None or rows == []:
        return None
    need(threading.current_thread() is threading.main_thread(),
         "FORMULA_R5_ORIGINAL_OWNER_THREAD_REQUIRED")
    service._serial()
    if type(rows) is not list:
        rows = [None]
    results = []
    for selected in rows:
        identity = selected.get("preparation_id") if type(selected) is dict else None
        try:
            row = _policy_row(authority, identity)
            state = service.original._wall_owner._walls.get(row["component_instance_id"])
            journal = service._journals.get(row["input_sha256"])
            need(state is not None and journal is not None and journal.entry is state._entry,
                 "FORMULA_R5_SAME_EXISTING_ENTRY_REQUIRED")
            core = bind_qualified_formula_core(existing_original_entry=state._entry,
                original_normal_loader=state._loader, authority=authority,
                capability=authority.capability, preparation_id=identity)
            available = [{"key": key, **_detached(core.provenance(key)),
                          "selection_kind": "explicit_internal_symbol" if
                          core.port(key).symbol.startswith("_") else "selected_function"}
                         for key in (*CORE_KEYS, *EXTRA_PORTS)]
            results.append({"preparation_id": identity, "status": ORIGIN_ONLY,
                "input_sha256": row["input_sha256"], "owner_scope": _detached(row["owner_scope"]),
                "component_instance_id": row["component_instance_id"],
                "formula_api_ref": _detached(row["formula_api_ref"]),
                "formula_register_ref": _detached(row["formula_register_ref"]),
                "available_ports": available, "missing_port_keys": []})
        except (ValueError, KeyError, OSError, TypeError, AttributeError, RuntimeError) as error:
            results.append(_unavailable(identity, error))
    unavailable = [item["preparation_id"] for item in results if item["status"] != ORIGIN_ONLY]
    return _detached({"schema_version": "mas-formula-port-preparation-summary/1.0",
        "status": ORIGIN_ONLY if not unavailable else "typed_unavailable_or_partial",
        "conclusion_ceiling": ORIGIN_ONLY, "preparations": results,
        "unbound_preparation_ids": unavailable, "scientific_ready": False,
        "scientific_execution": False, "numeric_calls": 0, "solver_runs": 0,
        "LLM_calls": 0, "Store_writes": 0})


def append_prepared_capabilities(service, cached):
    """Copy an already-prepared JSON summary; never read an Owner or resource."""
    if cached is None:
        return False
    value = _detached(cached)
    need(type(service.public_pipeline_status) is dict, "FORMULA_R5_EXISTING_PUBLIC_STATUS_REQUIRED")
    service.public_pipeline_status["formula_preparation_v1"] = value
    return True
