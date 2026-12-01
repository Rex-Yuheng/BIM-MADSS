"""Fixed successor loader plus unchanged normal primitive/read interfaces."""
import mas_runtime as original
from mas_runtime import (WORKSPACE, PRODUCT, HERE, ENTRY_MODULE, REFERENCE_FIELDS,
    READ_FALSE_FLAGS, JSONNumber, ToolUnavailable, strict_json, need, sha256, hash_string, source_json_default)
from env_candidate_execution_seam.owner_source_successor_r2.adapter import source_selection as fixed_source

SOURCE_SELECTION = "four-candidate-owner-successor"


def select_backend(jsonschema_version=None, *, source_selection=SOURCE_SELECTION):
    need(source_selection == SOURCE_SELECTION, "EXACT_FOUR_CANDIDATE_SOURCE_SELECTION_REQUIRED")
    return fixed_source.select_backend(jsonschema_version)


def read_original_report(*, existing_original_entry=None, reference=None, consuming_path=None,
        jsonschema_version=None, source_selection=SOURCE_SELECTION):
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
    return result
