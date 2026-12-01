"""MAS Source tools and exact read-only integration; no scientific dispatcher.

The CLI reuses the installed Source selector and existing public owner reads.
Explicit business tools register the exact received seven-role target mapping;
that registration is not scientific execution or owner authority activation.
"""
from __future__ import annotations

import argparse
import ast
from contextlib import contextmanager
from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import sys
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
PRODUCT = HERE.parent.parent
WORKSPACE = PRODUCT.parent.parent
PACKAGE = PRODUCT / "backend/package"
MANIFEST = "UNIFIED_ENV_ENTRY_SUCCESSOR_CLOSURE_SOURCE_CANDIDATE_R1.json"
MANIFEST_SHA256 = "350f26cdb911f5b4812a8525b546d1f3a153fa03f841e3c5e0260a3f17414805"
PACKAGE_VERSION = "0.14-source-candidate"
SUCCESSOR_PACKAGE = HERE.parent / "retained_read_use_successor"
SUCCESSOR_MANIFEST_SHA256 = "94a3539e6a2df9289dbf549c07e602b0feb92d2f153d0c205346020f185aa40c"
SUCCESSOR_PACKAGE_VERSION = "0.15-retained-read-source-candidate"
EXTF_OWNER_PACKAGE = HERE.parent / "extf45_owner_successor"
EXTF_OWNER_MANIFEST_SHA256 = "dc1d5c1dd498ab14dbb217889019c0eaee9f238c607ac4cbea1c0bfacd5bb5e8"
EXTF_OWNER_PACKAGE_VERSION = "0.17-extf45-owner-integration-source-candidate"
LOADER_SHA256 = "491d99db3c4b3fca8fd0ad96d8c85bcb7b6029368a5db9b925930bedc0caef86"
PACKAGE_INIT_SHA256 = "00448671ec3a8571f2c174c64a5b61e273edeed30632b1942256de086e7fb5c8"
ENTRY_MODULE = "mas_installed_product.local_entry"
REFERENCE_FIELDS = {"preparation_id", "input_sha256", "result_id", "result_sha256",
                    "ENV_result_sha256", "mode_id"}
READ_FALSE_FLAGS = ("ENV_called", "preparation_created", "job_created", "result_sealed")
PACKET_FALSE_FLAGS = ("ENV_executed", "Store_written", "Host_called", "Start_B_started",
                      "formal_search_enabled")
TOOLS = ("dependencies", "interfaces", "backend-source", "display", "owner-read",
         "business-registry", "business-read")


class ToolUnavailable(RuntimeError):
    """A local tool dependency is unavailable; independent tools may continue."""


class JSONNumber(str):
    """Original JSON number token; never a rounded calculation input."""


def need(condition: bool, code: str) -> None:
    if not condition:
        raise ToolUnavailable(code)


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def source_json_default(value):
    """Represent genuine read-only mappings in CLI diagnostics without mutation."""
    if isinstance(value, Mapping):
        return dict(value)
    raise TypeError("Unsupported tool diagnostic value: " + type(value).__name__)


def hash_string(value: Any) -> bool:
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def strict_json(raw: bytes) -> Any:
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "DUPLICATE_JSON_KEY")
            value[key] = item
        return value

    def nonfinite(_):
        raise ToolUnavailable("NONFINITE_JSON_NUMBER")

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                          parse_float=JSONNumber, parse_int=JSONNumber,
                          parse_constant=nonfinite)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ToolUnavailable("INVALID_UTF8_JSON") from error


def canonical(value: Any) -> str:
    """Replay the existing JS sorted-key canonical form using original tokens."""
    if isinstance(value, JSONNumber):
        return str(value)
    if isinstance(value, list):
        return "[" + ",".join(canonical(item) for item in value) + "]"
    if isinstance(value, dict):
        keys = sorted(value, key=lambda key: key.encode("utf-16-be"))
        return "{" + ",".join(canonical(key) + ":" + canonical(value[key]) for key in keys) + "}"
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def dependencies() -> dict[str, Any]:
    try:
        version = importlib.metadata.version("jsonschema")
        dependency = {"status": "detected", "version": version}
    except importlib.metadata.PackageNotFoundError:
        dependency = {"status": "unavailable", "version": None, "reason": "JSONSCHEMA_NOT_INSTALLED"}
    return {"python": {"executable": sys.executable, "version": sys.version,
                       "implementation": sys.implementation.name},
            "jsonschema": dependency,
            "selection_scope": "local_engineering_Source_only",
            "scientific_qualification_created": False}


@contextmanager
def without_bytecode():
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        yield
    finally:
        sys.dont_write_bytecode = previous


def selected_source(source_selection="original"):
    need(source_selection in ("original", "retained-read-use-successor", "extf45-owner-successor"),
         "UNKNOWN_EXACT_SOURCE_SELECTION")
    if source_selection == "retained-read-use-successor":
        return SUCCESSOR_PACKAGE, SUCCESSOR_MANIFEST_SHA256, SUCCESSOR_PACKAGE_VERSION
    if source_selection == "extf45-owner-successor":
        return EXTF_OWNER_PACKAGE, EXTF_OWNER_MANIFEST_SHA256, EXTF_OWNER_PACKAGE_VERSION
    return PACKAGE, MANIFEST_SHA256, PACKAGE_VERSION


def select_backend(jsonschema_version: str | None = None, *, source_selection="original"):
    """Use the genuine normal selector. Do not instantiate its public entry."""
    version = jsonschema_version or importlib.metadata.version("jsonschema")
    need(type(version) is str and bool(version), "EXACT_JSONSCHEMA_VERSION_REQUIRED")
    package, manifest_sha256, package_version = selected_source(source_selection)
    for relative, digest in (("mas_installed_product/__init__.py", PACKAGE_INIT_SHA256),
                             ("mas_installed_product/installed_source_loader.py", LOADER_SHA256),
                             (MANIFEST, manifest_sha256)):
        path = package / relative
        observed = path.lstat()
        need(path.is_file() and not path.is_symlink() and observed.st_nlink == 1,
             "SELECTED_SOURCE_FILE_CUSTODY_UNAVAILABLE")
        need(not any(parent.is_symlink() or parent.is_junction()
                     for parent in (path.parent, *path.parents)),
             "SELECTED_SOURCE_REPARSE_UNAVAILABLE")
        need(sha256(path.read_bytes()) == digest, "SELECTED_SOURCE_BOOTSTRAP_HASH_MISMATCH:" + relative)
    for logical, relative in (("mas_installed_product", "mas_installed_product/__init__.py"),
                               ("mas_installed_product.installed_source_loader",
                                "mas_installed_product/installed_source_loader.py")):
        cached = sys.modules.get(logical)
        if cached is not None:
            need(Path(getattr(cached, "__file__", "")).resolve() == (package / relative).resolve(),
                 "SELECTED_SOURCE_CACHED_ORIGIN_CONFLICT:" + logical)
    if str(package) not in sys.path:
        sys.path.insert(0, str(package))
    with without_bytecode():
        source = importlib.import_module("mas_installed_product.installed_source_loader")
        loader = source.LocalInstalledManifestImport(
            manifest_relative_path=MANIFEST, manifest_sha256=manifest_sha256,
            package_version=package_version, jsonschema_version=version)
        entry_class = loader.load_public_export(ENTRY_MODULE, "LocalProjectBaselineEntry")
    return loader, entry_class, version


def backend_source(jsonschema_version: str | None = None, *, source_selection="original") -> dict[str, Any]:
    loader, entry_class, version = select_backend(jsonschema_version, source_selection=source_selection)
    # This is the existing pinned manifest's export protocol, not a new catalogue.
    package, _, _ = selected_source(source_selection)
    manifest = strict_json((package / MANIFEST).read_bytes())
    exports = [{"member_id": row["member_id"], "source": row["relative_path"],
                "sha256": row["sha256"], "public_exports": row["source_export_ids"]}
               for row in manifest["members"] if row.get("source_export_ids")]
    return {"status": "SELECTED_SOURCE_PUBLIC_ENTRY_LOADED", "source_selection": source_selection,
            "manifest_sha256": loader.manifest_sha256,
            "package_version": loader.package_version, "selected_jsonschema_version": version,
            "member_count": int(manifest["member_count"]), "declared_export_protocol": exports,
            "loaded_public_entry": entry_class.__module__ + "." + entry_class.__name__,
            "entry_instantiated": False, "original_Store_opened": False,
            "current_scientific_qualification": "not_assessed_by_Source_loading"}


def source_interfaces() -> dict[str, Any]:
    """Inspect the repository's existing implementation pointers without imports."""
    prototype = WORKSPACE / "bim_agent_prototype"
    inventory = prototype / "verify_agent_folder_granularity.py"
    inventory_raw = inventory.read_bytes()
    tree = ast.parse(inventory_raw, filename=str(inventory))
    assignment = next(node for node in tree.body if isinstance(node, ast.Assign)
                      and any(isinstance(target, ast.Name) and target.id == "EXPECTED_FOLDERS"
                              for target in node.targets))

    def source_path(node):
        if isinstance(node, ast.Name) and node.id == "ROOT":
            return prototype
        need(isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)
             and isinstance(node.right, ast.Constant) and type(node.right.value) is str,
             "EXISTING_IMPLEMENTATION_POINTER_SHAPE_CHANGED")
        return source_path(node.left) / node.right.value

    pointers = []
    for row in assignment.value.elts:
        fields = {ast.literal_eval(key): value for key, value in zip(row.keys, row.values)}
        folder = source_path(fields["folder"])
        implementations = ast.literal_eval(fields["package_implementation"])
        modules = []
        for filename in implementations:
            path = folder / filename
            raw = path.read_bytes()
            parsed = ast.parse(raw, filename=str(path))
            # Read-only parsing/compilation has no Agent invocation or side effect.
            compile(parsed, str(path), "exec")
            classes = []
            for cls in (node for node in parsed.body if isinstance(node, ast.ClassDef)):
                methods = [{"name": method.name, "arguments": ast.unparse(method.args)}
                           for method in cls.body if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef))
                           and not method.name.startswith("_")]
                if methods:
                    constructor = next((method for method in cls.body if isinstance(method, ast.FunctionDef)
                                        and method.name == "__init__"), None)
                    classes.append({"name": cls.name, "constructor_arguments":
                                    ast.unparse(constructor.args) if constructor else None,
                                    "public_methods": methods})
            functions = [{"name": node.name, "arguments": ast.unparse(node.args)}
                         for node in parsed.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                         and not node.name.startswith("_")]
            modules.append({"source": path.relative_to(WORKSPACE).as_posix(), "bytes": len(raw),
                            "sha256": sha256(raw), "classes": classes, "public_functions": functions,
                            "source_compile": "passed", "Agent_executed": False})
        pointers.append({"kind": ast.literal_eval(fields["kind"]),
                         "name": ast.literal_eval(fields["name"]), "interfaces": modules})
    from business_role_registry import load_role_registry
    target_registry = load_role_registry(WORKSPACE)
    return {"status": "EXISTING_SOURCE_POINTERS_CHECKED", "inventory_source":
            inventory.relative_to(WORKSPACE).as_posix(), "inventory_sha256": sha256(inventory_raw),
            "pointer_count": len(pointers), "pointers": pointers,
            "target_role_mapping": target_registry["mapping"],
            "role_mapping_source": target_registry["source_pin"],
            "role_mapping_boundary": target_registry["boundary"],
            "current_role_mapping": "exact_G28_target_mapping_registered_not_seven_running_processes",
            "execution_qualification": "not_assessed", "runtime_dispatch_created": False,
            "scope": "existing_implementation_Source_pointers_not_current_authority"}


@dataclass(frozen=True)
class ReadOnlyDisplay:
    original_raw: bytes
    projection_sha256: str
    known_original_values: tuple[tuple[str, str | None], ...]
    accepted_saved_at_start_result: str

    def summary(self) -> dict[str, Any]:
        return {"status": "EXACT_READONLY_PACKET_VALIDATED", "packet_bytes": len(self.original_raw),
                "packet_sha256": sha256(self.original_raw), "projection_sha256": self.projection_sha256,
                "known_original_values": dict(self.known_original_values),
                "accepted_saved_at_start_result": self.accepted_saved_at_start_result,
                "precision": "original_value_lexemes_preserved_no_calculation",
                "read_scope": "existing_display_transport_not_current_owner_read_admission"}


def validate_display(raw: bytes, expected_projection_sha256: str) -> ReadOnlyDisplay:
    need(hash_string(expected_projection_sha256), "EXPLICIT_PROJECTION_SHA256_REQUIRED")
    packet = strict_json(raw)
    need(type(packet) is dict and packet.get("schema_version") == "mas-readonly-dynamo-display/1.0",
         "READONLY_PACKET_SCHEMA_REQUIRED")
    need(all(packet.get(flag) is False for flag in PACKET_FALSE_FLAGS), "READONLY_PACKET_EFFECT_BOUNDARY")
    projection = packet.get("shared_projection")
    need(type(projection) is dict and projection.get("schema_version") == "mas-shared-slot-range-display/1.0-source"
         and projection.get("fixture_only") is False, "EXISTING_NONFIXTURE_PROJECTION_REQUIRED")
    digest = packet.get("projection_sha256")
    need(digest == expected_projection_sha256 and projection.get("projection_sha256") == digest,
         "EXACT_PROJECTION_IDENTITY_MISMATCH")
    body = {key: value for key, value in projection.items() if key != "projection_sha256"}
    need(sha256(canonical(body).encode("utf-8")) == digest, "SHARED_PROJECTION_CONTENT_HASH_MISMATCH")
    need(all(hash_string(packet.get(key)) for key in
             ("original_event_sha256", "frozen_input_sha256", "original_association_sha256", "association_sha256")),
         "ORIGINAL_DISPLAY_HASH_BINDINGS_REQUIRED")
    effects = projection.get("effects")
    need(type(effects) is dict and all(effects.get(key) is False for key in
             ("ENV_called", "Store_written", "result_sealed", "scientific_authorization_created")),
         "SHARED_PROJECTION_EFFECT_BOUNDARY")
    reports = packet.get("known_original_reports")
    need(type(reports) is list and len(reports) == 4 and
         all(type(row) is dict for row in reports) and
         {row.get("role") for row in reports} == {"CORE", "EXTF", "INSL", "INTF"},
         "EXACT_FOUR_DISPLAY_SLOT_BINDINGS_REQUIRED")
    slots = projection.get("slots")
    need(type(slots) is list and len(slots) == 4 and all(type(slot) is dict for slot in slots),
         "HASH_BOUND_FOUR_SLOT_PROJECTION_REQUIRED")
    for row in reports:
        value = row.get("value_lexeme")
        need(value is None or type(value) is str, "ORIGINAL_VALUE_LEXEME_REQUIRED")
        joined = [slot for slot in slots if slot.get("slot_binding", {}).get("role") == row["role"]
                  and slot["slot_binding"].get("slot_instance_id") == row.get("slot_instance_id")]
        need(len(joined) == 1, "ORIGINAL_REPORT_TO_HASH_BOUND_SLOT_JOIN_REQUIRED")
        current = joined[0].get("current")
        if current is None:
            need(value is None and row.get("reference") is None and row.get("original_result") is None,
                 "UNAVAILABLE_SLOT_CANNOT_ACQUIRE_RESULT")
        else:
            need(type(current) is dict and current.get("fixture_only") is False and
                 current.get("value_lexeme") == value and current.get("reference") == row.get("reference")
                 and current.get("basis") == row.get("basis"), "ORIGINAL_REPORT_HASH_BOUND_RESULT_MISMATCH")
        if value is not None:
            reference = row.get("reference")
            need(type(reference) is dict and set(reference) == REFERENCE_FIELDS
                 and reference.get("mode_id") == "material_mode"
                 and all(hash_string(reference[key]) for key in
                         ("input_sha256", "result_sha256", "ENV_result_sha256")),
                 "ORIGINAL_SIX_FIELD_REFERENCE_REQUIRED")
            need(row.get("unit") == "kgCO2eq" and type(row.get("module_scope")) is list,
                 "ORIGINAL_UNIT_AND_MODULE_SCOPE_REQUIRED")
            for field in ("original_result", "original_read_report"):
                pin = row.get(field)
                need(type(pin) is dict and hash_string(pin.get("sha256")) and
                     type(pin.get("route")) is str and pin["route"].startswith("/"),
                     "ORIGINAL_REPORT_SOURCE_PIN_REQUIRED")
            need(row["original_result"]["sha256"] == reference["result_sha256"],
                 "ORIGINAL_RESULT_SOURCE_HASH_MISMATCH")
    saved = packet.get("accepted_saved_at_start_result")
    need(saved == "pending", "SAVED_AT_START_OWNER_PROOF_NOT_SUPPLIED_BY_DISPLAY_TRANSPORT")
    return ReadOnlyDisplay(raw, digest, tuple((row["role"], row["value_lexeme"]) for row in reports), saved)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ToolUnavailable("READONLY_LOOPBACK_REDIRECT_REFUSED")


def read_display(base_url: str, expected_projection_sha256: str, timeout: float = 5.0) -> ReadOnlyDisplay:
    need(type(base_url) is str, "EXPLICIT_LOOPBACK_DISPLAY_URL_REQUIRED")
    parsed = urlsplit(base_url)
    need(parsed.scheme == "http" and parsed.hostname == "127.0.0.1" and parsed.username is None
         and parsed.password is None and parsed.path in ("", "/") and not parsed.query and not parsed.fragment
         and parsed.port is not None and 1 <= parsed.port <= 65535, "EXACT_LOOPBACK_ORIGIN_REQUIRED")
    need(type(timeout) in (int, float) and math.isfinite(timeout) and timeout > 0,
         "POSITIVE_FINITE_READ_TIMEOUT_REQUIRED")
    origin = "http://127.0.0.1:" + str(parsed.port)
    opener = build_opener(ProxyHandler({}), NoRedirect())

    def get(route):
        request = Request(origin + route, headers={"Accept": "application/json", "Cache-Control": "no-store"},
                          method="GET")
        try:
            with opener.open(request, timeout=timeout) as response:
                need(response.status == 200, "READONLY_ENDPOINT_NOT_READY")
                need(response.headers.get_content_type() == "application/json", "READONLY_ENDPOINT_JSON_REQUIRED")
                return response.read()
        except HTTPError as error:
            raise ToolUnavailable("READONLY_ENDPOINT_HTTP_" + str(error.code)) from error
        except (URLError, TimeoutError, OSError) as error:
            raise ToolUnavailable("READONLY_LOOPBACK_CONNECTION_UNAVAILABLE") from error

    def check_status():
        status = strict_json(get("/runtime-status.json"))
        need(type(status) is dict and status.get("schema_version") == "mas-local-display-runtime/1.0"
             and status.get("state") == "ready", "READONLY_DISPLAY_RUNTIME_UNAVAILABLE")
        need(status.get("projection_sha256") == expected_projection_sha256, "RUNTIME_PROJECTION_IDENTITY_MISMATCH")
        need(all(status.get(flag) is False for flag in PACKET_FALSE_FLAGS if flag != "formal_search_enabled"),
             "READONLY_RUNTIME_EFFECT_BOUNDARY")

    check_status()
    result = validate_display(get("/display-projection.json"), expected_projection_sha256)
    check_status()
    return result


def read_original_report(*, existing_original_entry=None, reference=None, consuming_path=None,
                         jsonschema_version=None, source_selection="original"):
    """Same-process integration only: forward to the genuine existing owner.

    The original method owns current admission/custody checks. This function
    creates no Store, actor, grant, scientific input or HTTP substitute actor.
    """
    need(existing_original_entry is not None, "EXISTING_ORIGINAL_ENTRY_NOT_SUPPLIED")
    need(type(reference) is dict and set(reference) == REFERENCE_FIELDS, "EXACT_ORIGINAL_REFERENCE_REQUIRED")
    need(consuming_path in ("path_a", "path_b"), "EXACT_CONSUMING_PATH_REQUIRED")
    _, entry_class, _ = select_backend(jsonschema_version, source_selection=source_selection)
    need(type(existing_original_entry) is entry_class, "GENUINE_SELECTED_ORIGINAL_ENTRY_REQUIRED")
    result = existing_original_entry.open_analysis_report(reference=reference, consuming_path=consuming_path)
    need(type(result) is dict and all(result.get(flag) is False for flag in READ_FALSE_FLAGS),
         "ORIGINAL_READ_OPERATION_EFFECT_BOUNDARY")
    need(result.get("reference") == reference and result.get("consuming_path") == consuming_path,
         "ORIGINAL_READ_REFERENCE_OR_PATH_MISMATCH")
    return result  # Preserve original raw bytes, ledger and read_admission unchanged.


def run_tool(tool: str, *, url=None, projection_sha256=None, jsonschema_version=None,
             existing_project=None, source_selection="original") -> dict[str, Any]:
    """Finite independent Source tools, with one local refusal per failed tool."""
    try:
        need(tool in TOOLS, "UNKNOWN_SOURCE_TOOL")
        if tool == "dependencies":
            output = dependencies()
        elif tool == "interfaces":
            output = source_interfaces()
        elif tool == "backend-source":
            output = backend_source(jsonschema_version, source_selection=source_selection)
        elif tool == "display":
            need(url is not None, "EXPLICIT_LOOPBACK_DISPLAY_URL_REQUIRED")
            output = read_display(url, projection_sha256).summary()
        elif tool == "business-registry":
            from business_runtime import business_registry
            output = business_registry(workspace=WORKSPACE)
        elif tool == "business-read":
            need(url is not None, "EXPLICIT_LOOPBACK_DISPLAY_URL_REQUIRED")
            from business_runtime import consume_registered_business
            output = consume_registered_business(workspace=WORKSPACE,
                display_url=url, projection_sha256=projection_sha256)
            if output.get("status") in ("unavailable", "partial"):
                return {"tool": tool, "status": output["status"], "output": output,
                        "continuation_policy": "continue_independent_requested_tools"}
        else:
            if existing_project is None:
                read_original_report()
            if existing_project.reason is not None:
                return {"tool": tool, "status": "unavailable", "reason": existing_project.reason,
                        "exception_type": existing_project.exception_type, "blocking_scope": tool,
                        "continuation_policy": "continue_independent_requested_tools"}
            output = existing_project.read()
            if any(row["status"] != "ok" for row in output["reports"]):
                return {"tool": tool, "status": "partial", "output": output,
                        "continuation_policy": "continue_independent_requested_tools"}
        return {"tool": tool, "status": "ok", "output": output}
    except Exception as error:
        return {"tool": tool, "status": "unavailable", "reason": str(error),
                "exception_type": type(error).__name__, "blocking_scope": tool,
                "continuation_policy": "continue_independent_requested_tools"}


def run_once(tools: list[str], **options) -> dict[str, Any]:
    # An explicit caller batch is not a fixed Agent chain or background scheduler.
    results = [run_tool(tool, **options) for tool in tools]
    return {"schema_version": "mas-engineering-tool-run/1.0", "operation": "explicit_existing_tools_once",
            "results": results, "formal_search_enabled": False,
            "scientific_execution": "not_requested_or_authorized_by_this_entry",
            "original_Store_owner_startup_requested": options.get("existing_project") is not None,
            "new_business_Store_created": False, "new_Agent_dispatch_created": False}


def observe(tools: list[str], *, interval: float = 5.0, iterations: int | None = None, **options):
    """Repeat explicit independent read tools; retain no business state or cache.

    A failed tool is retried on the next observation. The previous packet is
    never emitted as current after a failed read. Callers own this iterator's
    lifetime; there are no child processes, scientific callbacks or kill paths.
    """
    need(type(interval) in (int, float) and math.isfinite(interval) and interval > 0,
         "POSITIVE_FINITE_OBSERVATION_INTERVAL_REQUIRED")
    need(iterations is None or type(iterations) is int and iterations > 0,
         "POSITIVE_OBSERVATION_ITERATIONS_REQUIRED")
    sequence = 0
    while iterations is None or sequence < iterations:
        sequence += 1
        yield {"observation_sequence": sequence, "observation_clock": "local_process_not_scientific_Clock",
               **run_once(tools, **options)}
        if iterations is None or sequence < iterations:
            time.sleep(interval)


def cli_watch_summary(observation):
    """Summarize CLI serialization only; keep programmatic report objects intact."""
    result = dict(observation)
    result["cli_output"] = "watch_summary_full_reports_available_via_run_once"
    result["results"] = []
    for tool_result in observation["results"]:
        tool_copy = dict(tool_result)
        if tool_result["tool"] == "owner-read" and "output" in tool_result:
            output = dict(tool_result["output"])
            output["reports"] = []
            for report in tool_result["output"]["reports"]:
                row = {key: report[key] for key in ("role", "consuming_path", "status", "reason",
                    "exception_type", "reference", "result_bytes", "result_sha256", "original_result_bytes_equal",
                    "value_lexeme", "unit", *READ_FALSE_FLAGS) if key in report}
                if "read_admission" in report:
                    admission = report["read_admission"]
                    row["read_admission"] = {key: admission[key] for key in ("schema_version", "status", "reason",
                        "current_owner_acceptance", "execution_origin_acceptance", "read_nonrevocation",
                        "root_registration", "read_boundary", "execution_authorized_by_read_admission") if key in admission}
                output["reports"].append(row)
            tool_copy["output"] = output
        result["results"].append(tool_copy)
    return result


def install_cli_guard() -> None:
    """Fail an attempted side effect locally; never terminate another process."""
    denied = {"sqlite3.connect", "sqlite3.connect/handle", "subprocess.Popen", "os.system", "os.exec",
              "os.posix_spawn", "os.startfile", "os.remove", "os.rmdir", "os.rename"}

    def guard(event, args):
        if event in denied:
            raise ToolUnavailable("SOURCE_CLI_EFFECT_REFUSED:" + event)
        if event != "open" or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        path = Path(os.fsdecode(args[0]))
        if re.search(r"\.(?:sqlite3?|db)(?:-(?:wal|shm|journal))?$", path.name, re.IGNORECASE):
            raise ToolUnavailable("SOURCE_CLI_DATABASE_OPEN_REFUSED")
        mode = args[1]
        flags = args[2] if len(args) > 2 and isinstance(args[2], int) else 0
        if (isinstance(mode, str) and any(character in mode for character in "wax+")) or flags & (
                os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            raise ToolUnavailable("SOURCE_CLI_FILE_WRITE_REFUSED")

    sys.addaudithook(guard)


def main(args=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools", nargs="*", metavar="TOOL", help="independent tool names: " + ", ".join(TOOLS))
    parser.add_argument("--url", help="exact running display origin, http://127.0.0.1:<port>/")
    parser.add_argument("--projection-sha256", help="explicit expected shared projection hash")
    parser.add_argument("--jsonschema-version", help="exact local Source dependency selection; default: detected literal")
    parser.add_argument("--raw-packet", action="store_true", help="display only: emit unchanged original packet bytes")
    parser.add_argument("--watch", action="store_true", help="repeat independent read tools as JSON lines; Ctrl+C stops this CLI")
    parser.add_argument("--interval", type=float, default=5.0, help="local read observation interval in seconds")
    parser.add_argument("--iterations", type=int, help="optional positive observation count for a bounded read run")
    parser.add_argument("--existing-project", action="store_true",
                        help="owner-read: normal single-owner existing-only startup for the exact original project; may recover interrupted jobs")
    parser.add_argument("--retained-read-use-successor", action="store_true",
                        help="select the exact 0.15 three-result reader package; current read acceptance still requires its actual installed Root registration")
    parser.add_argument("--status-port", type=int,
                        help="watch only: expose actual in-memory observations on a loopback read-only status server")
    parsed = parser.parse_args(args)
    parsed.tools = parsed.tools or ["dependencies", "interfaces", "backend-source"]
    sys.dont_write_bytecode = True
    if parsed.iterations is not None and not parsed.watch:
        parser.error("--iterations requires --watch")
    if parsed.watch and (not math.isfinite(parsed.interval) or parsed.interval <= 0
                         or parsed.iterations is not None and parsed.iterations <= 0):
        parser.error("--watch requires a positive finite interval and positive optional iterations")
    if parsed.existing_project and ("owner-read" not in parsed.tools or parsed.raw_packet):
        parser.error("--existing-project requires owner-read and cannot use --raw-packet")
    if parsed.status_port is not None and (not parsed.watch or not 1 <= parsed.status_port <= 65535):
        parser.error("--status-port requires --watch and a valid TCP port")
    owner = None
    counters = None
    if parsed.existing_project:
        from existing_project import ExistingProjectReports, install_existing_project_guard
        counters, trace_sql = install_existing_project_guard()
        owner = ExistingProjectReports(parsed.jsonschema_version, trace_sql=trace_sql,
            source_selection="retained-read-use-successor" if parsed.retained_read_use_successor else "original")
    else:
        install_cli_guard()
    if parsed.raw_packet:
        if parsed.tools != ["display"] or parsed.watch:
            parser.error("--raw-packet requires the single display tool without --watch")
        try:
            raw = read_display(parsed.url, parsed.projection_sha256).original_raw
        except Exception as error:
            sys.stderr.write(json.dumps({"status": "unavailable", "reason": str(error)}) + "\n")
            return 2
        sys.stdout.buffer.write(raw)
        return 0
    options = dict(url=parsed.url, projection_sha256=parsed.projection_sha256,
                   jsonschema_version=parsed.jsonschema_version, existing_project=owner,
                   source_selection="retained-read-use-successor" if parsed.retained_read_use_successor else "original")
    result = None
    exit_code = 0
    live_status = None

    def publish_status(value):
        if live_status is not None:
            try:
                live_status.publish(value)
            except Exception as error:
                print(json.dumps({"operation": "live_status_publish", "status": "unavailable",
                    "reason": str(error), "exception_type": type(error).__name__,
                    "continuation_policy": "continue_independent_requested_tools"}), flush=True)

    try:
        if parsed.status_port is not None:
            try:
                from live_status import LiveStatusServer
                live_status = LiveStatusServer(parsed.status_port)
                live_status.start()
            except Exception as error:
                live_status = None
                print(json.dumps({"operation": "live_status_start", "status": "unavailable",
                    "reason": str(error), "exception_type": type(error).__name__,
                    "continuation_policy": "continue_independent_requested_tools"}), flush=True)
        if owner is not None:
            owner.open()
        if parsed.watch:
            if owner is not None:
                started = {"operation": "existing_original_owner_start",
                    "status": "ready" if owner.reason is None else "unavailable", "reason": owner.reason,
                    "exception_type": owner.exception_type, "effects": owner.effects(),
                    "connection_observations": dict(counters)}
                publish_status(started)
                print(json.dumps(started, ensure_ascii=False, default=source_json_default), flush=True)
            for result in observe(parsed.tools, interval=parsed.interval, iterations=parsed.iterations,
                                  **options):
                summary = cli_watch_summary(result)
                if counters is not None:
                    summary["connection_observations"] = dict(counters)
                publish_status(summary)
                print(json.dumps(summary, ensure_ascii=False, default=source_json_default), flush=True)
        else:
            result = run_once(parsed.tools, **options)
            exit_code = 2 if any(row["status"] != "ok" for row in result["results"]) else 0
    except KeyboardInterrupt:
        exit_code = 0
    except Exception as error:
        sys.stderr.write(json.dumps({"status": "unavailable", "reason": str(error)}) + "\n")
        exit_code = 2
    finally:
        if owner is not None:
            closed = owner.close()
            closed["connection_observations"] = counters
            if closed["close_error"] is not None:
                exit_code = 2
            if parsed.watch:
                publish_status(closed)
                print(json.dumps(closed, ensure_ascii=False, default=source_json_default), flush=True)
            elif result is not None:
                result["owner_lifecycle"] = closed
        if not parsed.watch and result is not None:
            print(json.dumps(result, ensure_ascii=False, indent=2, default=source_json_default))
        if live_status is not None:
            try:
                live_status.close()
            except Exception as error:
                print(json.dumps({"operation": "live_status_close", "status": "unavailable",
                    "reason": str(error), "exception_type": type(error).__name__}), flush=True)
    return exit_code


if __name__ == "__main__":
    sys.modules.setdefault("mas_runtime", sys.modules[__name__])
    raise SystemExit(main())
