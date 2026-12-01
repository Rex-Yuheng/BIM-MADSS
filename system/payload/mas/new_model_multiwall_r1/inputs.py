"""The unchanged native/source preparation with an owner-derived per-wall scope."""
from __future__ import annotations

import copy

from new_model_execution_candidate_r1.inputs import (RUNTIME, WORKSPACE, PREFIX, LOCATOR, NO_EFFECTS,
    canonical, document, pin, need, _fixture_markers, _pointer, _read, current_project_context)
from new_model_execution_candidate_r1.inputs import _prepare_source
from .scope import capture_read_use, project_for_observation, project_raw


def _catalog_with_actual_aliases(catalog):
    """Exact same original bytes at genuine common namespace alias locators."""
    rows = []
    for source in catalog["rows"]:
        release = copy.deepcopy(source["release_binding"])
        for name in ("manifest", "member", "source_profile"):
            actual = source["pins"][name]
            need({key: release[name][key] for key in ("bytes", "sha256")} == pin(source["raws"][name])
                 == {key: actual[key] for key in ("bytes", "sha256")},
                 "MULTIWALL_COMMON_SEMANTIC_ALIAS_BYTES_DRIFT")
            release[name] = copy.deepcopy(actual)
        rows.append({**source, "release_binding": release})
    return {**catalog, "rows": rows}


def _prepare_on_held_admission(*, capture_raw, admission, _catalog=None):
    from .admission import MultiWallAdmission
    from new_model_execution_candidate_r1.common_source import fixed_source_catalog
    need(type(admission) is MultiWallAdmission, "MULTIWALL_FIXED_OWNER_ADMISSION_REQUIRED")
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    # Reconstruct only Source operands here; original entry/Store use follows.
    with protected_admission_replay():
        admission.replay()
        if _catalog is None:
            with fixed_source_catalog() as catalog:
                return _prepare_from_catalog(capture_raw, admission, catalog)
        from new_model_execution_candidate_r1.common_source import _Catalog
        need(type(_catalog) is _Catalog, "MULTIWALL_ORIGINAL_LIVE_CATALOG_REQUIRED")
        _catalog.replay()
        return _prepare_from_catalog(capture_raw, admission, copy.deepcopy(dict(_catalog)))


def _prepare_from_catalog(capture_raw, admission, catalog):
    catalog = _catalog_with_actual_aliases(catalog)
    capture = document(capture_raw)
    capture_use = capture_read_use(base_binding=catalog["base_binding"],
        consumer_use=catalog["consumer_use"], read_receipt=admission.common_read.receipt())
    project, association = project_for_observation(observation=capture["observation"],
        original_project=admission.policy["original_store"], rule=admission.policy["multiwall_scope"],
        base_binding=catalog["base_binding"], consumer_use=capture_use)
    scoped_catalog = {**catalog, "scope": copy.deepcopy(project["scope"])}
    # Actual selected bindings, including a qualified alternative, drive the
    # existing ledger. Catalog.rows.selected is not a selection authority.
    prepared, blobs = _prepare_source(capture_raw=capture_raw, catalog=scoped_catalog,
                                     project_context=catalog["project_context"])
    raw = project_raw(project)
    prepared["native_binding"]["native_association"] = copy.deepcopy(capture["observation"]["native_association"])
    prepared.update(scientific_component_association=association,
        project_scope_raw_utf8=raw.decode("utf-8"), project_scope_pin=pin(raw))
    admission.register_project(prepared)
    prepared.pop("preparation_sha256", None)
    prepared["preparation_sha256"] = pin(canonical(prepared))["sha256"]
    blobs[pin(raw)["sha256"]] = raw
    return prepared, blobs


def prepare_current_design_source(*, capture_raw):
    """Fixed normal provider; arbitrary roots, raw prices and booleans absent."""
    from .admission import MultiWallAdmission
    admission = MultiWallAdmission()
    try:
        admission.load()
        return _prepare_on_held_admission(capture_raw=capture_raw, admission=admission)
    finally:
        admission.close()
