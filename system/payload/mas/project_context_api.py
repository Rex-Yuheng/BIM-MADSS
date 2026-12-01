"""Local OpenAPI/HTTP intake, registered reads and requested ECO execution.

Project inputs/uploads are separate from the original scientific Store. Saving
context or uploading a file schedules available deterministic business tools;
neither action calculates ENV/ECO, starts formal search or calls an LLM.
Explicit workflow/ECO POST requests additionally call the normal ECO owner seam.
GET and startup recovery never request that calculation.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
from eco_service_profile import _workspace
import re
from typing import Literal
import uuid

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from business_runtime import business_registry, consume_registered_business, run_business_tool
import business_read_tools as business_reads
from business_read_tools import NUMERIC_PROJECTION_SHA256, INPUT_DESCRIPTORS
from standard_capabilities import (dependency_status, read_ifc_material_snapshot,
    compare_ifc_materials, nsga2_configuration, OpenAIResponsesAdapter)

HERE = Path(__file__).resolve().parent
DEFAULT_RUNTIME_ROOT = HERE.parent / "business_state_r1"
MAX_UPLOAD_BYTES = 128 * 1024 * 1024
ROLE_DISPLAY_LABELS = {
    "project_bim_context": "Project, BIM and site context",
    "material_component_binding": "Material and component evidence binding",
    "environmental_assessment": "Environmental assessment",
    "economic_assessment": "Economic assessment",
    "constraint_evidence_quality": "Constraints, evidence quality and social diagnostics",
    "optimisation": "Optimisation",
    "explanation": "Explanation and report",
}
ECO_DEPENDENCY_TEXT = {
    "whole_wall_source": ("Whole-wall demolition service and actual material applicability",
        "Cover the loadbearing layer, insulation and interior/exterior finishes; avoid counting demolition and disposal twice."),
    "maintenance": ("Cost basis and current binding for the existing maintenance formula",
        "Reuse the existing annual 0.1% maintenance formula with its applicable installation cost basis. No separate maintenance price or interval is invented."),
    "project_quantities": ("Qualified quantities, events and shared allocation",
        "Enter installation, replacement and demolition weeks separately. The legacy shared-scaffolding rule awaits checking; wall area cannot replace billable scaffold area."),
    "formal_service_release": ("Formal service interface, review and release",
        "The new ECO service is not signed or released. Existing material releases do not cover whole-wall or shared-scaffolding services."),
}
# These are existing retrievable fixed-Code references, not new result receipts.
ROLE_TEXT_SOURCE = {"relative_path": "mas/business_runtime.py", "bytes": 5482,
    "sha256": "ad04b3d25feff216b51c2f68472b1e8a6dc40f00dd8f8116e6f0225807b8d1e8"}
ECO_TEXT_SOURCE = {"relative_path": "mas/eco_preparation_status.py", "bytes": 7505,
    "sha256": "67373af5e090687fc6a1eb1632b92cc44d91e13ccc53603b86c900e5c39a3e80"}
SOURCE_SCRIPT = re.compile(r"[\u3400-\u9fff]")


def english_diagnostic(reason, exception_type, native_error_code=None):
    if not SOURCE_SCRIPT.search(reason):
        return {"reason": reason}
    if native_error_code is None:
        match = re.search(r"\[(?:WinError|Errno) (\d+)\]", reason)
        native_error_code = int(match.group(1)) if match else None
    return {"reason": "The local service could not complete the request; inspect the exception type and native error code.",
        "exception_type": exception_type, "native_error_code": native_error_code,
        "original_detail_available": False}


def exception_diagnostic(error):
    return english_diagnostic(str(error), type(error).__name__,
        getattr(error, "winerror", None) or getattr(error, "errno", None))


def business_communication_view(value):
    """English wrapper fields; original producer objects and pins stay unchanged."""
    if isinstance(value, list):
        return [business_communication_view(row) for row in value]
    if not isinstance(value, dict):
        return value
    result = {key: business_communication_view(item) for key, item in value.items()}
    if isinstance(result.get("role_labels"), dict):
        result["role_labels"] = {role: ROLE_DISPLAY_LABELS.get(role, label)
            for role, label in result["role_labels"].items()}
        result["role_label_source"] = {"source_ref": ROLE_TEXT_SOURCE, "field_path": "ROLE_LABELS"}
    if isinstance(result.get("remaining_dependencies"), list):
        for row in result["remaining_dependencies"]:
            if isinstance(row, dict) and row.get("id") in ECO_DEPENDENCY_TEXT:
                row["label"], row["detail"] = ECO_DEPENDENCY_TEXT[row["id"]]
                row["original_text_source"] = {"source_ref": ECO_TEXT_SOURCE,
                    "field_path": "_GAPS[id=" + row["id"] + "]"}
    if isinstance(result.get("reason"), str) and result.get("exception_type"):
        diagnostic = english_diagnostic(result["reason"], result["exception_type"], result.get("native_error_code"))
        if diagnostic.get("original_detail_available") is False:
            reference = result.get("result_ref") or result.get("report_ref")
            if isinstance(reference, dict):
                diagnostic.update(original_detail_available=True,
                    original_diagnostic_ref={"source_ref": reference, "field_path": "reason"})
        result.update(diagnostic)
    return result


def current_wall_eco_observation(*, workspace=None):
    """Display the fixed native Run observation; it is not freeze admission."""
    pin = {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/"
           "current_wall_eco_capture_r2/Current_Wall_ECO_Observation_R2.json",
           "bytes": 49222, "sha256": "aab19a977288867f9b65f0fa01e8a054521bb59f7b9c9ff7f47354e25005a850"}
    workspace = _workspace() if workspace is None else workspace
    base = {"status": "unavailable", "reading_this_record_starts_Host": False,
            "saved_model_freeze_accepted": False, "scaffold_quantity_created": False}
    try:
        record = json.loads(business_reads._read_pinned(Path(workspace), pin))
        observation, freeze = record["observation"], record["freeze_candidate"]
        effects = record["effects"]
        if not (record["status"] == "OBSERVED_FREEZE_CANDIDATE_NOT_ADMITTED"
                and freeze["saved_model_freeze_accepted"] is False
                and effects["native_model_read"] is True
                and effects["model_writes"] == 0 and effects["Store_constructors"] == 0
                and all(effects[key] is False for key in ("ECO_called", "ENV_called", "LLM_called",
                    "RVT_saved", "Start_B_started", "Store_called", "formal_search_enabled",
                    "old_result_rebound", "scientific_authorization_created"))
                and hashlib.sha256(canonical(observation)).hexdigest() == freeze["observation_payload_sha256"]):
            raise ValueError("CURRENT_ECO_OBSERVATION_BOUNDARY_MISMATCH")
        return {**base, "status": "observed_candidate_not_admitted", "source_pin": pin,
            "observed_at_utc": observation["observed_at_utc"], "wall": observation["wall"],
            "layers": observation["compound_structure"]["layers"],
            "material_quantities": observation["nonpaint_material_quantities"]["items"],
            "wall_area": observation["wall_area"], "wall_volume": observation["wall_volume"],
            "exterior_triangle_count": observation["current_exterior_geometry"]["triangle_count"],
            "snapshot_id": freeze["snapshot_id"], "effects": effects,
            "scope": "native_observation_not_an_admitted_complete_freeze_or_scaffold_measurement"}
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {**base, **exception_diagnostic(error)}


def host_preview_observation():
    """Read the fixed MAS Host observation; never execute its graph."""
    relative = "dynamo/component_heatmap_business_r1/actual-host-run-r2.json"
    expected = "d9a4c17c76d7a69992fdea1f6b2f17f122faf2fb149817fcc417f7fdb355168c"
    try:
        def read_fixed(path):
            if path.is_symlink():
                raise ValueError("HOST_OBSERVATION_SOURCE_SYMLINK_REFUSED")
            with path.open("rb") as stream:
                before = os.fstat(stream.fileno())
                if before.st_nlink != 1:
                    raise ValueError("HOST_OBSERVATION_SINGLE_LINK_REQUIRED")
                raw = stream.read()
                after = os.fstat(stream.fileno())
            if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                    after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
                raise ValueError("HOST_OBSERVATION_SOURCE_CHANGED_DURING_READ")
            return raw

        raw = read_fixed(HERE.parent / relative)
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("HOST_OBSERVATION_RECEIPT_HASH_MISMATCH")
        record = json.loads(raw)
        pins = (record["graph"], record["uia"], record["repair"]["source"])
        names = ("MAS_Whole_Wall_Component_Business_Preview_r2_HOST_RUN_20261010.dyn",
                 "actual-host-run-uia-r2.txt", "component_preview_save_safe_r2.py")
        for pin, name in zip(pins, names):
            fixed = "dynamo/component_heatmap_business_r1/" + name
            if pin["path"] != fixed:
                raise ValueError("HOST_OBSERVATION_FIXED_MEMBER_REQUIRED")
            member = read_fixed(HERE.parent / fixed)
            if len(member) != pin["bytes"] or hashlib.sha256(member).hexdigest() != pin["sha256"]:
                raise ValueError("HOST_OBSERVATION_MEMBER_HASH_MISMATCH")
        return {"status": "observed", "record": record,
                "source": {"path": relative, "bytes": len(raw), "sha256": expected},
                "reading_this_record_starts_Host": False}
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {"status": "unavailable", **exception_diagnostic(error),
                "reading_this_record_starts_Host": False}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


class ProjectContext(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True,
                             allow_inf_nan=False)
    scaffold_installation_weeks: int = Field(ge=0, strict=True)
    scaffold_replacement_weeks: int = Field(ge=0, strict=True)
    location: str | None = Field(default=None, min_length=1, max_length=240)
    location_selection: dict | None = None


def location_catalogue(value):
    """Only identities already saved by the original DemoContext Owner preselect."""
    import copy
    from project_location_choices_r1 import unavailable
    catalogue = copy.deepcopy(value.get("location_choices") or unavailable("LOCATION_OPTIONS_NOT_AVAILABLE"))
    revision = value.get("revision") or {}
    factor = revision.get("regional_price_factor") or {}
    selection = (revision.get("regional_price_request") or {}).get("selection") or {}
    rows = catalogue.get("options", [])
    matches = [row for row in rows if factor.get("region_id") == row["region_id"]]
    if not matches and selection.get("coarse_state_estimate_explicitly_selected") is True:
        matches = [row for row in rows if selection.get("state_name") == row["label"]]
    catalogue["selected_region_id"] = matches[0]["region_id"] if len(matches) == 1 else None
    return catalogue


def owner_context_command(submitted, current):
    from project_demo_context_r1.contracts import SAVE_SCHEMA, command
    from project_location_choices_r1 import validate_location_selection
    if submitted.model_fields_set & {"location"}:
        raise ValueError("PROJECT_LOCATION_SELECTION_ONLY_NO_CALENDAR_YEAR_INPUT")
    catalogue = location_catalogue(current)
    resolved = validate_location_selection(submitted.location_selection, catalogue)
    old = current.get("context") or {}
    # The city/locality is existing metadata. Selecting a Bundesland does not
    # rename Karlsruhe or infer a city-to-state mapping.
    context = {key: getattr(submitted, key) for key in (
        "scaffold_installation_weeks", "scaffold_replacement_weeks")}
    same_region = catalogue.get("selected_region_id") == submitted.location_selection["region_id"]
    context["location"] = old["location"] if same_region and old.get("location") else resolved["location"]
    return command({"schema_version": SAVE_SCHEMA, "request_id": "demo-context-" + uuid.uuid4().hex,
        "expected_context_revision_id": current.get("context_revision_id"), "context": context,
        "regional_price_selection": resolved["regional_price_selection"]})


class ExplanationPreparation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    model: str = Field(min_length=1, max_length=200)
    input_text: str = Field(min_length=1, max_length=262144)
    instructions: str | None = Field(default=None, max_length=65536)
    max_output_tokens: int | None = Field(default=None, gt=0, strict=True)


class FilePurpose(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_id: str = Field(pattern=r"^[0-9a-f]{64}\.(pdf|ifc)$")
    document_role: Literal["project_document", "material_variant_model", "reference_literature"]


class StartBCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: str = Field(pattern=r"^[A-Za-z0-9_.:-]{1,160}$")
    expected_input_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class EcoCalculationCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    project_inputs: dict | None = None


def eco_foundation_status(eco, calculation=None):
    """Project registered preparation outputs without creating qualification."""
    eco = eco if isinstance(eco, dict) else {}
    prepared = eco.get("project_input_preparation", {})
    prepared = prepared if isinstance(prepared, dict) else {}
    quantities = prepared.get("functional_trial_preparation", {})
    maintenance = prepared.get("maintenance_preparation", {})
    interface = prepared.get("service_interface_preparation", {})
    quantities = quantities if isinstance(quantities, dict) else {}
    maintenance = maintenance if isinstance(maintenance, dict) else {}
    interface = interface if isinstance(interface, dict) else {}
    quantity_prepared = quantities.get("status") == "FUNCTIONAL_TEST_QUANTITIES_PREPARED_NOT_ADMITTED"
    source_prepared = eco.get("source_preparation", {}).get("status") == "prepared_unsigned"
    mechanisms = interface.get("implemented_mechanisms", {})
    interface_prepared = (isinstance(mechanisms, dict) and interface.get("current_bound") is False
        and all(mechanisms.get(key) is True for key in ("complete_payload", "atomic_staging_readback",
            "same_id_same_bytes_idempotent", "changed_bytes_conflict", "exact_admitted_local_resolver",
            "role_isolation", "mode_isolation", "shared_owner_engine")))
    formula = maintenance.get("formula", {})
    maintenance_prepared = (isinstance(formula, dict)
        and formula.get("status") == "located_existing_method" and maintenance.get("status") != "invalid")
    consumer_adapter = maintenance.get("consumer_adapter", {})
    consumer_adapter = consumer_adapter if isinstance(consumer_adapter, dict) else {}
    consumer_binding = consumer_adapter.get("consumer_binding", {})
    explicit_parameters = (isinstance(consumer_binding, dict)
        and consumer_binding.get("exact_project_rate_argument_available") is True
        and consumer_binding.get("installed_C0_argument_available") is True)
    calculation = calculation if isinstance(calculation, dict) else {}
    invoked = calculation.get("registered_execution", {}).get("registered_tool_invoked") is True
    calculated = calculation.get("ECO_calculated") is True or any(
        scope.get("calculated") is True for scope in calculation.get("scope_results", {}).values()
        if isinstance(scope, dict))
    total_available = calculation.get("ECO_calculated") is True and calculation.get("ECO_value") is not None
    return [
        {"capability_id": "ECO_source_preparation", "name": "ECO service source preparation",
         "status": "pending_formal_release" if source_prepared or quantity_prepared else "unavailable",
         "detail": ("Service-source preparation awaits the affected review and formal release. This API does not read unreleased prices; the R2 record is retained for provenance."
            if source_prepared or quantity_prepared else "Service-source preparation has not returned; prices are unavailable.")},
        {"capability_id": "ECO_native_quantity_preparation", "name": "ECO native quantity preparation",
         "status": "prepared_not_admitted" if quantity_prepared else "unavailable",
         "detail": ("R6 prepared native quantities for composite demolition, separate insulation and single-face scaffolding. Installation, replacement and demolition weeks remain separate; binding this quantity use to the planned test-scenario events is pending."
            if quantity_prepared else "Native quantity preparation is unavailable for this request; other independent preparation states are retained.")},
        {"capability_id": "ECO_service_interface_preparation", "name": "ECO full-payload interface preparation",
         "status": "candidate_tested_unbound" if interface_prepared else "unavailable",
         "detail": ("Full payloads, atomic saves, original-byte readback and identity, role and replay mechanisms have been tested. The current owner is unbound; actual release and local admission remain pending."
            if interface_prepared else "No verifiable candidate interface state was returned; file presence does not establish a current binding.")},
        {"capability_id": "ECO_maintenance_preparation", "name": "ECO maintenance input preparation",
         "status": "pending_bindings" if maintenance_prepared else "unavailable",
         "explicit_C0_r_interface_prepared": explicit_parameters,
         "detail": (("The explicit C0/r parameter interface is connected. " if explicit_parameters else "The explicit C0/r parameter interface state was not returned. ")
            + "The existing maintenance formula is retained, pending the exact project installation C0 and qualified real discount rate r context. Related unreleased prices await formal release."
            if maintenance_prepared else "Maintenance input preparation is unavailable; no default C0 or r is supplied.")},
        {"capability_id": "ECO_registered_calculation", "name": "ECO registered calculation tool",
         "status": "invoked" if invoked else "registered_not_run",
         "detail": ("The registered economic-role tool requested the normal owner calculation entry; each scope returns according to its actual qualification."
            if invoked else "The normal owner calculation entry is registered. Run the workflow explicitly to request calculation.")},
        {"capability_id": "ECO_actual_result", "name": "ECO actual cost result",
         "status": "calculated" if total_available else "partial" if calculated else "unavailable",
         "detail": ("The current owner entry returned costs; original precision, sources and applicability are retained." if total_available else
            "Some scopes can be calculated; unmet scopes still limit the total cost." if calculated else
            "Amounts are unavailable. See each economic calculation scope for unmet conditions; preparation does not establish a calculated cost.")},
    ]


class ProjectRuntime:
    def __init__(self, *, root: Path, workspace=None,
                 display_url="http://127.0.0.1:43808/"):
        self.root = root.resolve()
        self.workspace = (_workspace() if workspace is None else workspace).resolve()
        self.display_url = display_url
        self.root.mkdir(parents=True, exist_ok=True)
        self.state_path = self.root / "project-context.json"
        self.state = {"context": None, "context_id": None, "files": []}
        if self.state_path.is_file():
            self.state = json.loads(self.state_path.read_bytes())
        self.last_run = None
        self.running = False
        self.lock = asyncio.Lock()

    def persist(self):
        if self.state_path.is_file():
            backup = self.root / ("project-context.preimage." + uuid.uuid4().hex + ".json")
            with backup.open("xb") as stream:
                stream.write(self.state_path.read_bytes())
        staged = self.root / ("project-context.stage." + uuid.uuid4().hex + ".json")
        with staged.open("xb") as stream:
            stream.write(canonical(self.state))
            stream.flush()
            os.fsync(stream.fileno())
        # Both exact targets are confined to this project-input runtime root.
        if staged.parent != self.root or self.state_path.parent != self.root:
            raise ValueError("PROJECT_CONTEXT_ATOMIC_TARGET_REFUSED")
        os.replace(staged, self.state_path)

    def context_view(self):
        from autonomous_business_scheduler import _context
        context = self.state.get("context")
        readiness = _context(context)
        return {"status": "ready" if readiness["context_ready"] else "pending",
                "complete": readiness["context_ready"],
                "missing_fields": readiness["missing_fields"], "invalid_fields": readiness["invalid_fields"],
                "legacy_scaffold_weeks": context.get("scaffold_weeks") if context else None,
                "context": context, "context_id": self.state.get("context_id"),
                "files": [row for row in self.state.get("files", [])
                          if row.get("document_role") != "reference_literature"],
                "heatmap_design_references": [row for row in self.state.get("files", [])
                          if row.get("document_role") == "reference_literature"],
                "scope": "project_inputs_not_scientific_result_rebinding"}

    def save_context(self, context: ProjectContext):
        value = context.model_dump(exclude_none=True)
        self.state["context"] = value
        self.state["context_id"] = "project-context-sha256:" + hashlib.sha256(canonical(value)).hexdigest()
        self.persist()

    async def cycle(self, trigger, *, execute_eco=False, project_inputs=None):
        async with self.lock:
            if not self.state.get("context"):
                raise HTTPException(409, "PROJECT_CONTEXT_REQUIRED_BEFORE_NEW_ANALYSIS")
            self.running = True
            context = dict(self.state["context"])
            context_id = self.state["context_id"]
            try:
                cycle = await asyncio.to_thread(consume_registered_business,
                    workspace=self.workspace, display_url=self.display_url,
                    projection_sha256=NUMERIC_PROJECTION_SHA256, context=context,
                    execute_eco=execute_eco, project_inputs=project_inputs)
                self.last_run = {**cycle, "run_id": uuid.uuid4().hex,
                    "trigger": trigger, "project_context_id": context_id,
                    "observed_at": datetime.now(timezone.utc).isoformat(),
                    "new_scientific_assessment": cycle.get("eco_calculation", {}).get("effects", {}).get("ECO_called") is True,
                    "scientific_admission_created": False,
                    "original_result_contexts_preserved": True}
            finally:
                self.running = False
        return self.status()

    def eco_status(self):
        from autonomous_business_scheduler import eco_not_executed
        run = self.last_run or {}
        observed_context_id = run.get("project_context_id")
        current_context_id = self.state.get("context_id")
        value = run.get("outputs", {}).get("ECO_calculation")
        if not isinstance(value, dict):
            value = eco_not_executed()
        if run and observed_context_id != current_context_id:
            value = {**eco_not_executed("ECO_RESULT_CONTEXT_CHANGED"), "status": "stale",
                "previous_observation": {"project_context_id": observed_context_id,
                    "run_id": run.get("run_id"), "observed_at": run.get("observed_at"),
                    "result": value}}
        return business_communication_view({**value, "project_context_id": observed_context_id,
            "observed_project_context_id": observed_context_id,
            "current_project_context_id": current_context_id,
            "context_matches_current": bool(run) and observed_context_id == current_context_id,
            "tool_name": "execute_eco_project",
            "registered_tool_invoked": value.get("registered_execution", {}).get("registered_tool_invoked") is True,
            "run_id": run.get("run_id"), "observed_at": run.get("observed_at"),
            "dispatch_summary": run.get("dispatch_summary"),
            "read_starts_calculation": False})

    def status(self):
        registry = business_registry(workspace=self.workspace)
        from autonomous_business_scheduler import DEPENDENCIES
        from component_heatmap import build_component_heatmap
        from path_b_start_freeze_r1.client import current_freeze
        from path_b_start_freeze_r1.component_view_r2 import component_range_collection, project_owner_component
        frozen = current_freeze()
        current_component = project_owner_component(frozen)
        nodes = (self.last_run or {}).get("capabilities", [])
        if isinstance(nodes, dict):
            nodes = list(nodes.values())
        roles = []
        for role, responsibilities in registry["mapping"].items():
            matched = [node for node in nodes if node.get("role", node.get("role_id")) == role]
            roles.append({"role_id": role, "label": ROLE_DISPLAY_LABELS.get(role, role),
                "responsibilities": responsibilities,
                "status": "registered" if not matched else (
                    "available" if all(n.get("status") in ("ok", "available", "completed") for n in matched)
                    else "unavailable" if all(n.get("status") == "unavailable" for n in matched)
                    else "pending" if all(n.get("status") == "pending" for n in matched)
                    else "configured_not_run" if all(n.get("status") == "disabled" for n in matched)
                    else "partial"), "tools": matched})
        outputs = (self.last_run or {}).get("outputs", {})
        result = outputs.get("original_ENV_reports", {})
        original_rows = result.get("output", {}).get("results", [])
        eco = outputs.get("ECO_inputs", {})
        calculation = self.eco_status()
        dependencies = dependency_status()
        packages = dependencies["dependencies"]
        return business_communication_view({"status": "running" if self.running else "ready" if self.last_run else "registered",
            "context": self.context_view(), "roles": roles,
            "registration_source": registry["source_pin"],
            "foundation": [
                {"name": "Seven roles and eleven responsibilities", "status": "registered", "detail": "Exact G28 mapping; scheduled by input dependencies"},
                {"name": "Project context and PDF / IFC uploads", "status": "available", "detail": "HTTP / OpenAPI / multipart/form-data"},
                {"name": "Original result reads and quality diagnostics", "status": ("available" if result.get("status") == "ok" and outputs.get("display_identity", {}).get("status") == "ok" else "unavailable" if self.last_run else "ready"), "detail": "Read the sole owner's eight published A/B reports; retain original identities"},
                *eco_foundation_status(eco, calculation)],
            "extensions": [
                {"name": "IfcOpenShell material comparison", "status": "available" if packages["ifcopenshell"]["installed"] else "unavailable", "detail": "Check GlobalId and geometry within the same model; quantities and environmental results are not transferred"},
                {"name": "pymoo / NSGA-II", "status": "configured_not_run", "detail": "ENV / ECO objectives are retained; search is not run for this request"},
                {"name": "LLM result explanation API", "status": "prepared_not_run", "detail": "Official Responses API; remote calls are disabled for this request"}],
            "last_run": self.last_run, "existing_results": original_rows, "eco_preparation": eco,
            "eco_calculation": calculation, "tool_registry": registry["tools"],
            "dispatch_summary": (self.last_run or {}).get("dispatch_summary", {
                "logical_role_count": registry["logical_role_count"],
                "semantic_responsibility_count": sum(len(owners) for owners in registry["mapping"].values()),
                "task_count": len(DEPENDENCIES), "registered_tool_count": registry["registered_tool_count"],
                "registered_tool_invocations": 0, "registered_tool_attempts": 0,
                "python_capability_invocations": 0, "ECO_execution_requested": False, "ECO_called": False,
                "ECO_calculated": False}),
            "ifc_comparison": self.state.get("ifc_comparison", {
                "status": "pending", "reason": "BASELINE_AND_ALTERNATIVE_IFC_REQUIRED"}),
            "current_path_b_freeze": frozen,
            "component_heatmap": {**current_component,
                "state": "available" if current_component["status"] == "eligible_complete" else "unavailable",
                "freeze_id": frozen.get("freeze_id"),
                "input_sha256": frozen.get("input_sha256"),
                "reasons": current_component.get("reasons", [])},
            "component_display_summary": {"status": current_component["status"],
                "value_lexeme": current_component["value_lexeme"],
                "display_value": current_component["display_value"],
                "complete_current_wall_result": current_component["status"] == "eligible_complete",
                "freeze_id": frozen.get("freeze_id"),
                "reason": None if current_component["status"] == "eligible_complete" else
                    "PRIMARY_REPORT_REQUIRES_QUALIFIED_CURRENT_FROZEN_RESULT"},
            "component_ranges": component_range_collection(frozen),
            "data_package_display_secondary": {"scope": "data_package_display_trace_only",
                "summary": outputs.get("component_heatmap"),
                "historical_component_heatmap": build_component_heatmap(context=self.state.get("context"),
                    capture=outputs.get("current_wall"), owner_reports=result,
                    display=outputs.get("display_identity"))},
            "component_host_preview": host_preview_observation(),
            "current_wall_eco_observation": current_wall_eco_observation(workspace=self.workspace),
            "dependencies": dependencies,
            "effects": {"new_ENV_calls": 0, "new_original_Store_constructors": 0,
                "ECO_called": calculation.get("effects", {}).get("ECO_called") is True,
                "original_Store_written": False, "Host_called": False,
                "LLM_called": False, "formal_search_enabled": False},
            "claim_ceiling": "registered_tools_and_current_owner_gated_ECO_not_a_complete_live_model_loop"})


def create_app(*, runtime_root=None, workspace=None,
               display_url="http://127.0.0.1:43808/", unified_assessment=False):
    runtime = ProjectRuntime(root=Path(runtime_root or os.environ.get(
        "MAS_PROJECT_RUNTIME_ROOT", str(DEFAULT_RUNTIME_ROOT))),
        workspace=workspace, display_url=display_url)

    @asynccontextmanager
    async def lifespan(app):
        if not unified_assessment and runtime.state.get("context"):
            await runtime.cycle("startup_context_recovery_read_only")
        yield

    app = FastAPI(title="MAS project context and registered business tools",
        version="1.2.0", lifespan=lifespan)
    app.state.project_runtime = runtime

    @app.middleware("http")
    async def loopback_only(request: Request, call_next):
        origin = request.headers.get("origin")
        if (request.url.hostname != "127.0.0.1" or
            origin and origin not in ("http://127.0.0.1:43808", "http://127.0.0.1:44919")):
            return JSONResponse({"detail": "EXACT_LOCAL_PROJECT_ORIGIN_REQUIRED"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    if unified_assessment:
        return app

    def context_response(value):
        local = runtime.context_view()
        # This local input cache is not an original Store receipt. The owning
        # response retains its own revision, persistence and result identity.
        value = {**local, **value, "files": local["files"],
            "heatmap_design_references": local["heatmap_design_references"],
            "location_choices": location_catalogue(value),
            "legacy_context": runtime.state.get("legacy_context", runtime.state.get("context")),
            "legacy_context_id": runtime.state.get("legacy_context_id", runtime.state.get("context_id")), "construction_year_required": False}
        return business_communication_view(value)

    @app.get("/api/project-location-options")
    async def get_location_options():
        from project_demo_context_r1.api import owner_request
        status, value = await asyncio.to_thread(owner_request)
        return JSONResponse(location_catalogue(value), status_code=status)

    @app.get("/api/project-context")
    async def get_context():
        from project_demo_context_r1.api import owner_request
        status, value = await asyncio.to_thread(owner_request)
        return JSONResponse(context_response(value), status_code=status)

    @app.post("/api/project-context")
    async def save_context(context: ProjectContext):
        from project_demo_context_r1.api import owner_request
        status, current = await asyncio.to_thread(owner_request)
        if status != 200:
            return JSONResponse(context_response(current), status_code=status)
        try:
            cmd = owner_context_command(context, current)
        except (ValueError, KeyError, TypeError) as error:
            raise HTTPException(422, str(error)) from error
        status, saved = await asyncio.to_thread(owner_request, raw=canonical(cmd))
        if status == 200 and saved.get("original_store_persisted") is True:
            # Keep existing upload/tool clients on the exact accepted Owner
            # snapshot; do not claim this compatibility cache is another Store.
            if "legacy_context" not in runtime.state and type(runtime.state.get("context")) is dict:
                runtime.state["legacy_context"] = dict(runtime.state["context"])
                runtime.state["legacy_context_id"] = runtime.state.get("context_id")
            runtime.state["context"] = dict(saved["context"])
            runtime.state["context_id"] = saved["context_id"]
            runtime.state["original_context_revision_id"] = saved["context_revision_id"]
            runtime.persist()
        return JSONResponse(context_response(saved), status_code=status)

    @app.get("/api/business-status")
    def get_status():
        return runtime.status()

    @app.get("/api/component-heatmap-ranges")
    def get_component_ranges():
        return runtime.status()["component_ranges"]

    @app.get("/api/path-b/current-freeze")
    def get_current_freeze():
        from path_b_start_freeze_r1.client import owner_http
        status, raw = owner_http()
        return Response(content=raw, status_code=status, media_type="application/json")

    @app.post("/api/path-b/start")
    def start_path_b(command: StartBCommand):
        from path_b_start_freeze_r1.client import owner_http
        status, raw = owner_http(start_command=command.model_dump(exclude_none=True))
        return Response(content=raw, status_code=status, media_type="application/json")

    @app.post("/api/business-run")
    async def run_tools():
        return await runtime.cycle("explicit_registered_business_cycle", execute_eco=True)

    @app.get("/api/eco/status")
    def eco_status():
        return runtime.eco_status()

    @app.post("/api/eco/calculate")
    async def eco_calculate(command: EcoCalculationCommand | None = None):
        await runtime.cycle("explicit_registered_ECO_cycle", execute_eco=True,
            project_inputs=command.project_inputs if command is not None else None)
        return runtime.eco_status()

    @app.get("/api/eco-input-schema")
    def eco_schema():
        from eco_source_interface import eco_input_schema
        return eco_input_schema()

    @app.get("/api/eco-project-input-schema")
    def eco_project_schema():
        from eco_project_inputs import eco_project_input_schema
        return eco_project_input_schema()

    @app.get("/api/eco-project-inputs")
    def eco_project_template():
        return business_communication_view(run_business_tool("prepare_eco_project_inputs", role_id="economic_assessment",
            workspace=runtime.workspace, inputs={"context": runtime.state.get("context")}))

    @app.post("/api/eco-project-inputs/validate")
    def eco_project_validation(bundle: dict):
        return business_communication_view(run_business_tool("prepare_eco_project_inputs", role_id="economic_assessment",
            workspace=runtime.workspace, inputs={"bundle": bundle}))

    @app.get("/api/standard-interfaces")
    def standard_interfaces():
        return {"transport": "HTTP/1.1", "api_description": "OpenAPI 3.1",
            "validation": "JSON Schema 2020-12 / Pydantic",
            "upload": "multipart/form-data", "role_registry": business_communication_view(business_registry(workspace=runtime.workspace)),
            "optimisation": nsga2_configuration(pop_size=20,
                objectives=["embodied_gwp_kgco2e_m2", "life_cycle_cost_eur_m2"]),
            "LLM": {"interface": "OpenAI Responses API", "execution": "disabled_by_user_request"}}

    @app.post("/api/explanation/prepare")
    def prepare_explanation(value: ExplanationPreparation):
        return OpenAIResponsesAdapter().prepare(**value.model_dump())

    @app.patch("/api/project-files/metadata")
    async def classify_file(value: FilePurpose):
        async with runtime.lock:
            record = next((row for row in runtime.state["files"] if row["file_id"] == value.file_id), None)
            if record is None:
                raise HTTPException(404, "PROJECT_FILE_NOT_FOUND")
            if value.document_role == "material_variant_model" and record["kind"] != "ifc":
                raise HTTPException(422, "MATERIAL_VARIANT_REQUIRES_IFC")
            record["document_role"] = value.document_role
            record["used_as_project_assessment_input"] = False
            runtime.persist()
        return runtime.context_view()

    @app.post("/api/project-files")
    async def upload_files(files: list[UploadFile] = File(...)):
        if not runtime.state.get("context"):
            raise HTTPException(409, "PROJECT_CONTEXT_REQUIRED_BEFORE_FILE_ANALYSIS")
        added = []
        for upload in files:
            suffix = Path(upload.filename or "").suffix.lower()
            if suffix not in (".pdf", ".ifc"):
                raise HTTPException(415, "ONLY_PDF_AND_IFC_SUPPORTED")
            chunks, size = [], 0
            while chunk := await upload.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "PROJECT_FILE_EXCEEDS_128_MIB")
                chunks.append(chunk)
            raw = b"".join(chunks)
            if not raw or (suffix == ".pdf" and not raw.lstrip().startswith(b"%PDF-")) or (
                    suffix == ".ifc" and b"ISO-10303-21;" not in raw[:1024]):
                raise HTTPException(422, "FILE_CONTENT_DOES_NOT_MATCH_FORMAT")
            digest = hashlib.sha256(raw).hexdigest()
            file_id = digest + suffix
            folder = runtime.root / "files"
            folder.mkdir(exist_ok=True)
            path = folder / file_id
            if not path.exists():
                with path.open("xb") as stream:
                    stream.write(raw)
            elif path.read_bytes() != raw:
                raise HTTPException(409, "IMMUTABLE_UPLOAD_CONTENT_CONFLICT")
            try:
                if suffix == ".pdf":
                    import pymupdf
                    with pymupdf.open(stream=raw, filetype="pdf") as doc:
                        analysis = {"page_count": len(doc),
                            "text_characters": sum(len(page.get_text()) for page in doc),
                            "interpretation": "document_content_not_instructions_or_admitted_evidence"}
                else:
                    analysis = await asyncio.to_thread(read_ifc_material_snapshot, path=path)
                status = "ok"
            except Exception as error:
                status, analysis = "unavailable", {**exception_diagnostic(error), "exception_type": type(error).__name__}
            record = {"file_id": file_id, "filename": Path(upload.filename or file_id).name,
                "kind": suffix[1:], "sha256": digest, "bytes": size, "status": status,
                "analysis": analysis, "context_id": runtime.state["context_id"],
                "document_role": "material_variant_model" if suffix == ".ifc" else "project_document",
                "used_as_project_assessment_input": False}
            if not any(old["file_id"] == file_id for old in runtime.state["files"]):
                runtime.state["files"].append(record)
            added.append(record)
        ifcs = [row for row in runtime.state["files"] if row["kind"] == "ifc" and row["status"] == "ok"]
        comparison = {"status": "pending", "reason": "BASELINE_AND_ALTERNATIVE_IFC_REQUIRED",
            "existing_Revit_capture": INPUT_DESCRIPTORS["capture"],
            "cross_format_identity_binding": "not_inferred_from_names_or_materials"}
        if len(ifcs) >= 2:
            comparison = await asyncio.to_thread(compare_ifc_materials,
                baseline=runtime.root / "files" / ifcs[0]["file_id"],
                alternative=runtime.root / "files" / ifcs[-1]["file_id"])
        runtime.state["ifc_comparison"] = comparison
        runtime.persist()
        await runtime.cycle("project_file_uploaded")
        return {"status": "ok" if all(r["status"] == "ok" for r in added) else "partial",
                "files": added, "comparison": comparison}

    return app


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(create_app(), host="127.0.0.1", port=44919, access_log=False)
