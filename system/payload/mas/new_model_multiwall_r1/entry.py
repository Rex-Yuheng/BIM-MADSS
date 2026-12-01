"""Genuine component entry views over the one already-open original Store."""
from __future__ import annotations

import threading

from .inputs import canonical, need
from env_candidate_execution_seam.owner_source_successor_r2.adapter import api as original_api


class _OriginalComponentViews:
    def __init__(self, *, existing_original_entry, normal_loader, admission):
        from .admission import MultiWallAdmission
        need(type(admission) is MultiWallAdmission, "MULTIWALL_FIXED_ADMISSION_REQUIRED")
        admission.replay()
        original_api._borrow_original_entry(existing_original_entry, normal_loader)
        need(existing_original_entry.project == admission.policy["original_store"],
             "MULTIWALL_SAME_ORIGINAL_PROJECT_REQUIRED")
        self.original, self.loader, self.admission = existing_original_entry, normal_loader, admission
        self.thread = threading.get_ident()
        self.entries = {existing_original_entry.project["scope"]["component_id"]: existing_original_entry}

    def for_preparation(self, prepared):
        need(threading.get_ident() == self.thread, "MULTIWALL_ORIGINAL_OWNER_THREAD_REQUIRED")
        project = self.admission.project_for_preparation(prepared)
        component = project["scope"]["component_id"]
        self.original._same_original_store()
        if component not in self.entries:
            cls = self.loader.load_public_export("mas_installed_product.local_entry", "LocalProjectBaselineEntry")
            # This is a new view, not a Store/owner/namespace constructor. The
            # original constructor reuses owner._db/_mutex/_lock and namespace.
            entry = cls(original_store=self.original.owner, project_scope_raw=canonical(project))
            original_api._borrow_original_entry(entry, self.loader)
            need(all(getattr(entry, key) is getattr(self.original, key)
                     for key in ("owner", "db", "mutex", "lock", "namespace")),
                 "MULTIWALL_ORIGINAL_RESOURCES_MUST_BE_SHARED")
            self.entries[component] = entry
        entry = self.entries[component]
        need(entry.project == project, "MULTIWALL_ENTRY_SCOPE_MISMATCH")
        entry._same_original_store()
        return entry

    def for_scope(self, scope):
        """Borrow an already-qualified view; history never creates a capture."""
        need(threading.get_ident() == self.thread, "MULTIWALL_ORIGINAL_OWNER_THREAD_REQUIRED")
        project = self.admission.project_for_scope(scope)
        self.original._same_original_store()
        entry = self.entries.get(project["scope"]["component_id"])
        need(entry is not None and entry.project == project, "MULTIWALL_EXISTING_SCOPE_VIEW_REQUIRED")
        original_api._borrow_original_entry(entry, self.loader)
        need(all(getattr(entry, key) is getattr(self.original, key)
                 for key in ("owner", "db", "mutex", "lock", "namespace")),
             "MULTIWALL_ORIGINAL_RESOURCES_MUST_BE_SHARED")
        entry._same_original_store()
        return entry
