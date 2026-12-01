"""One local read port. Normal use remains unbound; synthetic custody is explicit.

This is a consumer Source candidate, not an owner, registry, Store or grant.
The fixture binding is a test input and never supplies production qualification.
"""
from __future__ import annotations

import copy
from decimal import Decimal, InvalidOperation
from pathlib import Path
from eco_service_profile import _workspace
import re

from common_base_read_r1.adapter import read_common_base, read_common_base_fixture, _fixture_root
from common_base_read_r1.contracts import FIXTURE_CLASS, canonical, sha, strict, validate_request, need
from eco_service_intake_candidate.file_custody import HeldFiles, relative


BINDING_NAME = "common-base-business-binding.fixture.json"
BINDING_SCHEMA = "mas-common-base-business-binding/0.1-explicit-fixture"

# Read demand is separate from the imported role/Tool catalogue.
FIELD_DEMAND = {
    "current_wall": ("identity", "physical"),
    "project_context": ("identity",),
    "original_ENV_reports": ("identity", "environment", "service_life"),
    "material_evidence_binding": ("identity", "physical"),
    "display_identity": ("identity",),
    "ENV_read_reuse": ("identity", "environment", "service_life"),
    "ECO_inputs": ("identity", "initial_installed_service_cost"),
    "ECO_calculation": ("identity", "initial_installed_service_cost"),
    "constraint_diagnostics": ("identity", "physical"),
    "SOC_source_collection": ("identity", "physical"),
    "quality_diagnostics": ("identity",),
    "component_heatmap": ("identity", "environment"),
    "report_references": ("identity",),
}
PAYLOAD_DEMAND = {
    "current_wall": ("capture",), "project_context": ("parameters",),
    "original_ENV_reports": ("reports",), "material_evidence_binding": ("capture", "reports"),
    "display_identity": ("display",), "ENV_read_reuse": ("reports",),
    "ECO_inputs": ("parameters",), "ECO_calculation": ("parameters",),
    "constraint_diagnostics": ("capture",), "SOC_source_collection": ("reports",),
    "quality_diagnostics": (), "component_heatmap": ("display",), "report_references": (),
}


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def numeric_lexeme(value, *, nonnegative=True):
    need(type(value) is str and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", value) is not None,
         "COMMON_BUSINESS_EXACT_NUMERIC_LEXEME_REQUIRED")
    try:
        number = Decimal(value)
    except InvalidOperation:
        need(False, "COMMON_BUSINESS_EXACT_NUMERIC_LEXEME_REQUIRED")
    need(number.is_finite() and (not nonnegative or number >= 0), "COMMON_BUSINESS_QUANTITY_INVALID")
    return number


def _unavailable(reason, *, task=None, fixture=False):
    return {"status": "unavailable", "reason": reason, "task_id": task,
            "fixture_only": fixture, "scientific_ready": False,
            "production_bridge_bound": False, "fields": {}, "payloads": {}}


class LocalDataAccess:
    """Normal fixed entry; no caller root, owner, callback or readiness setter."""

    fixture_only = False

    def __init__(self, request=None):
        self.request = copy.deepcopy(request)
        self.workspace = _workspace()
        self.calls = []
        self._results = {}

    def read_task(self, task_id):
        need(task_id in FIELD_DEMAND, "UNKNOWN_COMMON_BUSINESS_READ_TASK")
        fields = FIELD_DEMAND[task_id]
        self.calls.append({"task_id": task_id, "requested_fields": list(fields), "fixture_only": False})
        if self.request is None:
            return _unavailable("CURRENT_COMMON_BASE_READ_BRIDGE_NOT_BOUND", task=task_id)
        request = validate_request(self.request)
        request["consumer"].update(task_id=task_id, requested_fields=list(fields))
        observed = read_common_base(request)
        # This candidate has no production project/result/cost owner bridge.
        # Even an unexpected positive reader response is not such a bridge.
        reason = observed.get("reason") or "CURRENT_COMMON_BASE_BUSINESS_OWNER_BRIDGE_NOT_BOUND"
        return {**_unavailable(reason, task=task_id), "common_base": observed}

    def remember(self, result):
        self._results[result["tool"]] = sha(canonical(result))
        return result

    def require_result(self, result, tool_name):
        need(type(result) is dict and result.get("tool") == tool_name and result.get("status") == "ok"
             and self._results.get(tool_name) == sha(canonical(result)),
             "COMMON_BUSINESS_DEPENDENCY_VIEW_NOT_ISSUED_OR_CHANGED")
        return result["output"]

    def finish(self):
        return None


class _FixtureDataAccess(LocalDataAccess):
    fixture_only = True

    def __init__(self, *, fixture_root, evidence_class, request=None):
        need(evidence_class == FIXTURE_CLASS, "COMMON_BUSINESS_EXPLICIT_FIXTURE_REQUIRED")
        self.root = _fixture_root(fixture_root)
        with HeldFiles(self.root, (BINDING_NAME,)) as held:
            raw = held.raw[BINDING_NAME]
            binding = strict(raw, "common_business_fixture_binding")
            held.replay()
        need(set(binding) == {"schema_version", "fixture_only", "scientific_ready", "request",
             "context", "quantity_binding", "payloads", "display_url", "projection_sha256"},
             "COMMON_BUSINESS_CLOSED_FIXTURE_BINDING_REQUIRED")
        need(binding["schema_version"] == BINDING_SCHEMA and binding["fixture_only"] is True
             and binding["scientific_ready"] is False, "COMMON_BUSINESS_FIXTURE_PROMOTION_REFUSED")
        validate_request(binding["request"])
        need(set(binding["payloads"]) == {"capture", "reports", "display", "parameters"},
             "COMMON_BUSINESS_FINITE_FIXTURE_PAYLOADS_REQUIRED")
        need(type(binding["context"]) is dict and set(binding["context"]) == {
            "construction_year", "location", "scaffold_installation_weeks",
            "scaffold_replacement_weeks", "scaffold_demolition_weeks"},
            "COMMON_BUSINESS_CLOSED_PROJECT_CONTEXT_REQUIRED")
        from project_context_api import ProjectContext
        ProjectContext.model_validate(binding["context"])
        super().__init__(binding["request"] if request is None else request)
        self.binding, self.binding_pin = binding, pin(raw)
        self._seen_payloads, self._seen_fields = {}, {}
        self._validate_consumer()

    def _validate_consumer(self):
        request, expected = validate_request(self.request), self.binding["request"]
        need(request["base"] == expected["base"], "COMMON_BUSINESS_BASE_MODE_VERSION_OR_PIN_MISMATCH")
        need(all(request["consumer"][key] == expected["consumer"][key]
                 for key in ("workflow_path", "scenario_id", "use_scope_id")),
             "COMMON_BUSINESS_PATH_SCENARIO_OR_USE_MISMATCH")
        return request

    def _identity(self):
        request = self.binding["request"]
        return {"base_key_sha256": sha(canonical(request["base"])),
            "mode_id": request["base"]["mode_id"], "object_identity": request["base"]["object_identity"],
            "database_version": request["base"]["database_version"],
            "actual_record": request["base"]["actual_record"],
            **{key: request["consumer"][key] for key in ("workflow_path", "scenario_id", "use_scope_id")},
            "context_sha256": sha(canonical(self.binding["context"])),
            "quantity_sha256": sha(canonical(self.binding["quantity_binding"]))}

    def read_task(self, task_id):
        need(task_id in FIELD_DEMAND, "UNKNOWN_COMMON_BUSINESS_READ_TASK")
        request = self._validate_consumer()
        request["consumer"].update(task_id=task_id, requested_fields=list(FIELD_DEMAND[task_id]))
        view = read_common_base_fixture(request, fixture_root=self.root, evidence_class=FIXTURE_CLASS)
        need(view.get("fixture_only") is True and view.get("scientific_ready") is False,
             "COMMON_BUSINESS_FIXTURE_PROMOTION_REFUSED")
        for name, field in view["fields"].items():
            need(field["status"] == "source_field_observed", "COMMON_BUSINESS_REQUIRED_FIELD_UNAVAILABLE:" + name)
            self._seen_fields[field["source_ref"]["path"]] = field["source_ref"]
        if "identity" in view["fields"]:
            need(view["fields"]["identity"]["value"] == request["base"]["object_identity"],
                 "COMMON_BUSINESS_COMMON_IDENTITY_FIELD_MISMATCH")
        kinds = PAYLOAD_DEMAND[task_id]
        names = tuple(dict.fromkeys([BINDING_NAME, *(self.binding["payloads"][kind]["path"] for kind in kinds)]))
        payloads = {}
        with HeldFiles(self.root, names) as held:
            need(pin(held.raw[BINDING_NAME]) == self.binding_pin, "COMMON_BUSINESS_FIXTURE_BINDING_CHANGED")
            for kind in kinds:
                ref = self.binding["payloads"][kind]
                need(set(ref) == {"path", "bytes", "sha256"}, "COMMON_BUSINESS_EXACT_PAYLOAD_PIN_REQUIRED")
                relative(ref["path"])
                raw = held.raw[ref["path"]]
                need(pin(raw) == {key: ref[key] for key in ("bytes", "sha256")},
                     "COMMON_BUSINESS_PAYLOAD_ORIGINAL_PIN_MISMATCH")
                record = strict(raw, "common_business_fixture_payload")
                need(set(record) == {"fixture_only", "scientific_ready", "binding", "data"}
                     and record["fixture_only"] is True and record["scientific_ready"] is False,
                     "COMMON_BUSINESS_CLOSED_FIXTURE_PAYLOAD_REQUIRED")
                need(record["binding"] == self._identity(), "COMMON_BUSINESS_PAYLOAD_CONTEXT_QUANTITY_OR_IDENTITY_MISMATCH")
                payloads[kind] = record["data"]
                self._seen_payloads[ref["path"]] = ref
            held.replay()
        if "parameters" in payloads:
            parameters = payloads["parameters"]
            need(parameters["project_context"] == self.binding["context"] and
                 parameters["quantity_binding"] == self.binding["quantity_binding"],
                 "COMMON_BUSINESS_BOUND_PARAMETERS_OR_QUANTITY_MISMATCH")
            quantity = parameters["quantity_binding"]
            numeric_lexeme(quantity["value_lexeme"])
            need(quantity["object_identity"] == request["base"]["object_identity"],
                 "COMMON_BUSINESS_QUANTITY_OBJECT_IDENTITY_MISMATCH")
            cost = view["fields"].get("initial_installed_service_cost")
            if cost is not None:
                need(quantity["unit"] == cost["value"]["native_unit"], "COMMON_BUSINESS_NATIVE_QUANTITY_UNIT_MISMATCH")
        self.calls.append({"task_id": task_id, "requested_fields": list(FIELD_DEMAND[task_id]),
            "fixture_only": True, "observed_source_paths": view["observed_source_paths"],
            "payload_paths": [self.binding["payloads"][kind]["path"] for kind in kinds]})
        receipt = {"task_id": task_id, "base_key_sha256": view["base_key_sha256"],
            "consumer": view["consumer"], "field_pins": {name: value["source_ref"] for name, value in view["fields"].items()},
            "payload_sha256": sha(canonical(payloads)), "fixture_only": True,
            "scientific_ready": False, "production_bridge_bound": False}
        return {"status": "ok", "reason": None, "task_id": task_id, "fixture_only": True,
            "fields": view["fields"], "payloads": payloads, "receipt": receipt,
            "context": copy.deepcopy(self.binding["context"]), "quantity_binding": copy.deepcopy(self.binding["quantity_binding"])}

    def finish(self):
        names = (BINDING_NAME, *self._seen_payloads)
        with HeldFiles(self.root, names) as held:
            need(pin(held.raw[BINDING_NAME]) == self.binding_pin, "COMMON_BUSINESS_FIXTURE_BINDING_CHANGED")
            for name, ref in self._seen_payloads.items():
                need(pin(held.raw[name]) == {key: ref[key] for key in ("bytes", "sha256")},
                     "COMMON_BUSINESS_PAYLOAD_CHANGED_DURING_CYCLE")
            held.replay()
        base = self.request["base"]
        namespace = self.root / "authority" / "construction_release_projections" / base["mode_id"] / base["release_id"]
        refs = {row["path"]: row for row in (base["manifest"], base["member"], *self._seen_fields.values())}
        with HeldFiles(namespace, tuple(refs)) as held:
            for name, ref in refs.items():
                need(pin(held.raw[name]) == {key: ref[key] for key in ("bytes", "sha256")},
                     "COMMON_BUSINESS_COMMON_SOURCE_CHANGED_DURING_CYCLE")
            held.replay()


def fixture_access(*, fixture_root, evidence_class, request=None):
    return _FixtureDataAccess(fixture_root=fixture_root, evidence_class=evidence_class, request=request)


def checked_access(access):
    need(type(access) in (LocalDataAccess, _FixtureDataAccess), "COMMON_BUSINESS_FIXED_LOCAL_PORT_REQUIRED")
    return access
