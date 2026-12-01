"""Delegate old walls unchanged; input save/restore stays on their sole owner."""
from __future__ import annotations
from .contracts import canonical, unavailable
from .owner_store import DemoContextEntry
from project_location_choices_r1 import owner_location_choices, unavailable as no_location_choices


class DemoContextOwnerService:
    def __init__(self, *, original, existing_original_entry, admission, unavailable_reason=None):
        self.original, self.context_entry = original, None
        self.location_choices = no_location_choices("LOCATION_ORIGINAL_ADMISSION_REQUIRED")
        self.context_value = unavailable(unavailable_reason or "CURRENT_DEMO_CONTEXT_ORIGINAL_OWNER_USE_NOT_ROOT_BOUND")
        if admission is not None:
            try:
                self.context_entry = DemoContextEntry(existing_original_entry=existing_original_entry, admission=admission)
                self.context_value = self.context_entry.restore()
            except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                self.context_value = unavailable(str(error))
            if self.context_entry is not None:
                diagnostic = self.context_entry.cached_saved_record_binding_diagnostic()
                if diagnostic is not None:
                    self.context_value["saved_record_binding_diagnostic"] = diagnostic
            self.location_choices = owner_location_choices(admission)
        self.context_value["location_choices"] = self.location_choices

    def __getattr__(self, name):
        return getattr(self.original, name)

    def handle(self, operation, payload):
        if operation != "demo_context_save":
            return self.original.handle(operation, payload)
        if self.context_entry is None:
            return 503, canonical(self.context_value)
        self.context_value = self.context_entry.save(payload)
        self.context_value["location_choices"] = self.location_choices
        return 200, canonical(self.context_value)
