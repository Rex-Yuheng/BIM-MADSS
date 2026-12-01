"""Small official-library seams; importing this module performs no optional work.

IFC reads are explicit local input observations, never release admission. NSGA-II
may be configured, but search and LLM execution remain disabled in this module.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import importlib
from importlib import metadata
import json
from pathlib import Path
import re
from typing import Any, Sequence


OFFICIAL_SOURCES = {
    "ifcopenshell": [
        "https://github.com/IfcOpenShell/IfcOpenShell",
        "https://docs.ifcopenshell.org/autoapi/ifcopenshell/index.html",
        "https://docs.ifcopenshell.org/autoapi/ifcopenshell/util/element/index.html",
        "https://docs.ifcopenshell.org/ifcopenshell-python/geometry_processing.html",
    ],
    "pymoo": [
        "https://github.com/anyoptimization/pymoo",
        "https://pymoo.org/algorithms/moo/nsga2.html",
    ],
    "openai": [
        "https://github.com/openai/openai-python",
        "https://developers.openai.com/api/docs/guides/text",
    ],
    "openai-agents": [
        "https://github.com/openai/openai-agents-python",
        "https://developers.openai.com/api/docs/guides/agents/sdk",
    ],
}
_DEPENDENCIES = (
    ("ifcopenshell", "local_ifc_read_and_material_comparison", "business_input"),
    ("pymoo", "NSGA2_configuration_only", "optional_optimisation"),
    ("openai", "Responses_request_preparation_only", "optional_llm"),
    ("openai-agents", "official_Agent_Runner_extension_not_executed", "optional_llm"),
)
_GUID = re.compile(r"[0-3][0-9A-Za-z_$]{21}\Z")


class CapabilityError(ValueError):
    """Typed public refusal without arbitrary SDK exception text."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise CapabilityError(code)


def dependency_status() -> dict[str, Any]:
    """Inspect distribution metadata only; availability is not qualification."""
    result = {}
    for distribution, purpose, tier in _DEPENDENCIES:
        try:
            version = metadata.version(distribution)
        except metadata.PackageNotFoundError:
            version = None
        result[distribution] = {
            "installed": version is not None, "version": version,
            "purpose": purpose, "tier": tier,
        }
    return {
        "dependencies": result,
        "formal_search_runtime_enabled": False,
        "llm_execution_enabled": False,
        "availability_is_execution_qualification": False,
    }


def _optional(module_name: str) -> Any:
    try:
        return importlib.import_module(module_name)
    except (ImportError, OSError) as error:
        raise CapabilityError("OPTIONAL_DEPENDENCY_UNAVAILABLE:" + module_name) from error


def _json_bytes(value: Any) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")


def _digest(value: Any) -> str:
    return hashlib.sha256(_json_bytes(value)).hexdigest()


def _geometry_observation(*, element: Any, geometry_api: Any, settings: Any) -> dict[str, Any]:
    if getattr(element, "Representation", None) is None:
        return {"status": "unavailable", "reason": "IFC_REPRESENTATION_MISSING", "sha256": None}
    try:
        # Retain shape for the lifetime of the native geometry view.
        shape = geometry_api.create_shape(settings, element)
        vertices = tuple(shape.geometry.verts)
        faces = tuple(shape.geometry.faces)
        _require(bool(vertices) and bool(faces) and len(vertices) % 3 == 0
                 and len(faces) % 3 == 0, "IFC_TRIANGULATED_GEOMETRY_REQUIRED")
        points = [tuple(vertices[index:index + 3]) for index in range(0, len(vertices), 3)]
        triangles = sorted(
            tuple(sorted(points[index] for index in faces[offset:offset + 3]))
            for offset in range(0, len(faces), 3)
        )
        return {"status": "observed", "sha256": _digest(triangles),
                "triangle_count": len(triangles), "coordinate_unit": "m",
                "basis": "world_coordinate_triangle_vertices_exact_no_tolerance"}
    except Exception:
        return {"status": "unavailable", "reason": "IFC_GEOMETRY_UNAVAILABLE", "sha256": None}


def _material_observation(*, element: Any, element_api: Any) -> dict[str, Any]:
    try:
        material = element_api.get_material(element, should_skip_usage=False, should_inherit=True)
        if material is None:
            return {"status": "unavailable", "reason": "IFC_MATERIAL_ASSIGNMENT_MISSING", "sha256": None}
        assignment = material.get_info(include_identifier=False, recursive=True)
        properties = []
        for item in element_api.get_materials(element, should_inherit=True):
            psets = element_api.get_psets(item)
            # get_psets adds the STEP id at each top-level property-set record.
            # Exclude that transport id, retaining the actual property values.
            psets = {name: {key: value for key, value in fields.items() if key != "id"}
                     for name, fields in psets.items()}
            properties.append({"material": item.get_info(include_identifier=False, recursive=True),
                               "property_sets": psets})
        payload = {"assignment": assignment, "individual_material_properties": properties}
        return {"status": "observed", "sha256": _digest(payload), "payload": payload,
                "basis": "IFC_declared_assignment_and_material_properties_only"}
    except Exception:
        return {"status": "unavailable", "reason": "IFC_MATERIAL_READ_UNAVAILABLE", "sha256": None}


def read_ifc_material_snapshot(*, path: Path) -> dict[str, Any]:
    """Read one explicit UTF-8 STEP IFC, using official parsing/material/geometry APIs.

    The parser receives the very bytes pinned below, not a second path read.
    No IFC write, quantity transfer, EPD match, ENV calculation or admission occurs.
    """
    try:
        source_path = Path(path)
        _require(source_path.suffix.lower() == ".ifc", "IFC_STEP_FILE_REQUIRED")
        raw = source_path.read_bytes()
        text = raw.decode("utf-8-sig", errors="strict")
    except CapabilityError:
        raise
    except (OSError, TypeError, ValueError) as error:
        raise CapabilityError("IFC_INPUT_UNAVAILABLE_OR_NON_UTF8") from error
    ifc = _optional("ifcopenshell")
    geometry_api = _optional("ifcopenshell.geom")
    element_api = _optional("ifcopenshell.util.element")
    try:
        model = ifc.file.from_string(text)
        projects = model.by_type("IfcProject")
        _require(len(projects) == 1, "IFC_SINGLE_PROJECT_IDENTITY_REQUIRED")
        project_id = projects[0].GlobalId
        _require(type(project_id) is str and bool(_GUID.fullmatch(project_id)), "IFC_PROJECT_GLOBALID_INVALID")
        settings = geometry_api.settings()
        settings.set("use-world-coords", True)
        settings.set("convert-back-units", False)
        elements = {}
        for element in model.by_type("IfcElement"):
            global_id = element.GlobalId
            _require(type(global_id) is str and bool(_GUID.fullmatch(global_id)), "IFC_ELEMENT_GLOBALID_INVALID")
            _require(global_id not in elements, "IFC_DUPLICATE_ELEMENT_GLOBALID")
            elements[global_id] = {
                "global_id": global_id, "ifc_class": element.is_a(),
                "name": getattr(element, "Name", None),
                "material": _material_observation(element=element, element_api=element_api),
                "geometry": _geometry_observation(element=element, geometry_api=geometry_api, settings=settings),
            }
        _require(bool(elements), "IFC_ELEMENT_SET_EMPTY")
        return {
            "source": {"path": source_path.as_posix(), "bytes": len(raw),
                       "sha256": hashlib.sha256(raw).hexdigest()},
            "schema": model.schema, "project_global_id": project_id,
            "elements": elements, "scope": "IfcElement_stable_GlobalId_and_observed_geometry",
            "scientific_admission": False, "quantities_transferred": False,
        }
    except CapabilityError:
        raise
    except Exception as error:
        raise CapabilityError("IFC_PARSE_OR_IDENTITY_READ_FAILED") from error


def compare_ifc_materials(*, baseline: Path, alternative: Path) -> dict[str, Any]:
    """Observe material differences only after explicit same-model identity checks.

    Exact triangle comparison is conservative: a re-export with different
    tessellation is typed mismatch, not proof of a physical geometry change.
    """
    before = read_ifc_material_snapshot(path=baseline)
    after = read_ifc_material_snapshot(path=alternative)
    old, new = before["elements"], after["elements"]
    identity_same = (before["schema"] == after["schema"]
                     and before["project_global_id"] == after["project_global_id"]
                     and old.keys() == new.keys())
    rows = []
    for global_id in sorted(old.keys() | new.keys()):
        left, right = old.get(global_id), new.get(global_id)
        if left is None or right is None or left["ifc_class"] != right["ifc_class"]:
            status = "identity_mismatch"
            identity_same = False
        elif left["geometry"]["status"] != "observed" or right["geometry"]["status"] != "observed":
            status = "geometry_unavailable"
        elif left["geometry"]["sha256"] != right["geometry"]["sha256"]:
            status = "geometry_mismatch_or_reexport"
        elif left["material"]["status"] != "observed" or right["material"]["status"] != "observed":
            status = "material_unavailable"
        else:
            status = "unchanged" if left["material"]["sha256"] == right["material"]["sha256"] else "material_changed"
        rows.append({"global_id": global_id, "status": status,
                     "baseline": left, "alternative": right})
    geometry_same = all(row["status"] in ("unchanged", "material_changed", "material_unavailable") for row in rows)
    material_complete = all(row["status"] in ("unchanged", "material_changed") for row in rows)
    status = ("identity_mismatch" if not identity_same else
              "geometry_mismatch_or_unavailable" if not geometry_same else
              "material_evidence_incomplete" if not material_complete else "compared")
    return {
        "status": status, "same_model_identity_and_geometry_observed": identity_same and geometry_same,
        "baseline_source": before["source"], "alternative_source": after["source"],
        "rows": rows, "material_coverage_complete": material_complete,
        "material_change_global_ids": [row["global_id"] for row in rows
            if row["status"] == "material_changed" and identity_same and geometry_same],
        "scientific_admission": False, "quantities_transferred": False,
        "limits": ["IFC-declared materials are not reviewed EPD/release identities.",
                   "Only IfcElement identities and available triangulated geometry are compared.",
                   "Exact mesh equality is an observation, not complete model/semantic equivalence."],
    }


def nsga2_configuration(*, pop_size: int, objectives: Sequence[str]) -> dict[str, Any]:
    """Preserve explicitly supplied objective names; perform no evaluation."""
    _require(type(pop_size) is int and pop_size >= 2, "NSGA2_POPULATION_INVALID")
    _require(not isinstance(objectives, (str, bytes)) and isinstance(objectives, Sequence), "NSGA2_OBJECTIVES_REQUIRED")
    names = list(objectives)
    _require(bool(names) and all(type(name) is str and name.strip() for name in names)
             and len(names) == len(set(names)), "NSGA2_OBJECTIVES_INVALID")
    return {"algorithm": "pymoo.algorithms.moo.nsga2.NSGA2", "pop_size": pop_size,
            "objectives": names, "formal_search_runtime_enabled": False,
            "evaluation_performed": False, "minimize_called": False}


def create_nsga2(*, pop_size: int, objectives: Sequence[str]) -> dict[str, Any]:
    """Construct the genuine official algorithm only; no setup/run/minimize."""
    configuration = nsga2_configuration(pop_size=pop_size, objectives=objectives)
    nsga2 = _optional("pymoo.algorithms.moo.nsga2").NSGA2
    return {"configuration": configuration, "algorithm": nsga2(pop_size=pop_size)}


def run_optimisation(*_: Any, **__: Any) -> None:
    raise CapabilityError("FORMAL_SEARCH_RUNTIME_DISABLED")


def build_responses_request(*, model: str, input_text: str, instructions: str | None = None,
                            max_output_tokens: int | None = None) -> dict[str, Any]:
    """Build kwargs for the official OpenAI client.responses.create API."""
    _require(type(model) is str and bool(model.strip()), "LLM_MODEL_REQUIRED")
    _require(type(input_text) is str and bool(input_text.strip()), "LLM_INPUT_REQUIRED")
    _require(instructions is None or type(instructions) is str, "LLM_INSTRUCTIONS_INVALID")
    _require(max_output_tokens is None or (type(max_output_tokens) is int and max_output_tokens > 0),
             "LLM_MAX_OUTPUT_TOKENS_INVALID")
    request = {"model": model, "input": input_text, "store": False}
    if instructions is not None:
        request["instructions"] = instructions
    if max_output_tokens is not None:
        request["max_output_tokens"] = max_output_tokens
    return request


@dataclass(frozen=True)
class OpenAIResponsesAdapter:
    """Preparation-only API seam. No key read, client construction or Runner call."""

    def prepare(self, *, model: str, input_text: str, instructions: str | None = None,
                max_output_tokens: int | None = None) -> dict[str, Any]:
        return {"sdk": "openai", "client": "openai.OpenAI", "method": "responses.create",
                "kwargs": build_responses_request(model=model, input_text=input_text,
                    instructions=instructions, max_output_tokens=max_output_tokens),
                "execution_enabled": False, "remote_call_performed": False}

    def execute(self, *_: Any, **__: Any) -> None:
        raise CapabilityError("LLM_EXECUTION_DISABLED")


__all__ = ["CapabilityError", "OFFICIAL_SOURCES", "dependency_status",
           "read_ifc_material_snapshot", "compare_ifc_materials", "nsga2_configuration",
           "create_nsga2", "run_optimisation", "build_responses_request", "OpenAIResponsesAdapter"]
