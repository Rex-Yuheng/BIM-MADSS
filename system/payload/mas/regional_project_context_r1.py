"""Immutable Source context preparation; persistence stays with the original Owner."""
from __future__ import annotations

import copy
import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field
from regional_price_context_r1 import lookup_local_regional_price_factor


class DemoProjectContext(BaseModel):
    """Current demo inputs; source price dates and historical contexts stay separate."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)
    scaffold_installation_weeks: int = Field(ge=0, strict=True)
    scaffold_replacement_weeks: int = Field(ge=0, strict=True)
    location: str = Field(min_length=1, max_length=240)


def current_scaffold_phase_weeks(context):
    """Only the explicit two-phase context is eligible for new cost execution."""
    if type(context) is not dict or set(context) != set(DemoProjectContext.model_fields):
        raise ValueError("NEW_TWO_PHASE_CONTEXT_REVISION_REQUIRED")
    value = DemoProjectContext.model_validate(context)
    return {"installation": value.scaffold_installation_weeks,
            "replacement": value.scaffold_replacement_weeks}


def prepare_project_context_revision(*, identity, base_context, regional_price_request,
                                     legacy_context_ref=None):
    keys = {"mode", "project_id", "session_id", "context_revision", "workflow_path"}
    if (type(identity) is not dict or set(identity) != keys
            or identity["mode"] not in ("material_mode", "component_mode")
            or identity["workflow_path"] not in ("path_a_quick_feedback", "path_b_lifecycle_tradeoff")
            or any(type(identity[key]) is not str or not identity[key] for key in keys)
            or type(regional_price_request) is not dict
            or any(regional_price_request.get(key) != identity[key] for key in keys)):
        raise ValueError("REGIONAL_PROJECT_CONTEXT_IDENTITY_MISMATCH")
    context = DemoProjectContext.model_validate(base_context).model_dump()
    record = {"schema_version": "mas-project-context-demo/2.0",
        "identity": copy.deepcopy(identity), "project_context": context,
        "legacy_context_ref": copy.deepcopy(legacy_context_ref),
        "regional_price_request": copy.deepcopy(regional_price_request),
        "regional_price_factor": lookup_local_regional_price_factor(request=regional_price_request),
        "year_price_index": {"status": "future_extension", "required_for_demo": False,
            "execution_enabled": False, "factor": None,
            "interpolation_performed": False, "region_factor_used_as_time_index": False,
            "construction_year_used_as_price_period": False},
        "original_store_write_performed": False, "scientific_ready": False,
        "owner_store_persistence": "pending_exact_original_owner_context_binding",
        "context_preparation_creates_execution_authority": False}
    raw = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    return {**record, "project_context_revision_hash": digest,
            "project_context_revision_id": "project-context:sha256:" + digest}
