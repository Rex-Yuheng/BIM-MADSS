"""Current installed project using the genuine original Store and entry types."""
from env_candidate_owner_runner_r2.existing_project import ExistingProjectReports
from env_candidate_owner_runner_r2 import fixed_runtime as runtime


class InitializedProjectReports(ExistingProjectReports):
    """Same persistence-loop lifecycle, without fixed developer scope/history."""
    def __init__(self, jsonschema_version=None, *, trace_sql=None,
                 source_selection="four-candidate-owner-successor", runtime_admission=None):
        super().__init__(jsonschema_version, trace_sql=trace_sql,
                         source_selection=source_selection, use_historical_reports=False)
        from normal_entry_pool_bridge_r1 import bind_installed_project_runtime
        self.runtime_admission = runtime_admission if runtime_admission is not None else bind_installed_project_runtime()
        from normal_entry_pool_bridge_r1 import installed_lifecycle_ports
        runtime.need(type(self.runtime_admission) is installed_lifecycle_ports()["module"].InstallationRuntimeAdmission,
                     "INSTALLATION_GENUINE_RUNTIME_ADMISSION_REQUIRED")

    def open(self):
        runtime.need(not self.open_attempted, "EXISTING_PROJECT_OWNER_ALREADY_ATTEMPTED")
        self.open_attempted = True
        try:
            loader, entry_class, version = runtime.select_backend(self.jsonschema_version,
                source_selection=self.source_selection)
            self.loader, self.jsonschema_version = loader, version
            store_class = loader.load_public_export("mas_installed_product.backend.application", "Store")
            from normal_entry_pool_bridge_r1 import installed_lifecycle_ports
            ports = installed_lifecycle_ports()
            def before_store_constructor():
                self.constructor_calls += 1
            self.owner, self.entry = ports["module"].open_initialized_project(self.runtime_admission,
                original_store_class=store_class, original_entry_class=entry_class,
                before_store_constructor=before_store_constructor)
            self.scope_raw = self.runtime_admission.original_project_scope_raw
            self.startup_changes = self.owner._db.total_changes
            if self.trace_sql is not None:
                self.owner._db.set_trace_callback(self.trace_sql)
            self.inputs.replay()
        except Exception as error:
            self.reason, self.exception_type = str(error), type(error).__name__
            if self.owner is not None:
                try:
                    self.last_changes = self.owner._db.total_changes if self.owner._db is not None else None
                    self.owner.close()
                except Exception as secondary:
                    self.close_error = {"reason": str(secondary), "exception_type": type(secondary).__name__}
        return self

    def close(self):
        try:
            if self.owner is not None:
                self.last_changes = self.owner._db.total_changes if self.owner._db is not None else self.last_changes
                self.owner.close()
        except Exception as error:
            self.close_error = {"reason": str(error), "exception_type": type(error).__name__}
        safe_to_release = self.owner is None or (self.close_error is None
            and self.owner._close_returned is True and self.owner._close_unknown is False)
        if safe_to_release:
            try:
                self.inputs.close()
                self.inputs_closed = True
                self.runtime_admission.close()
            except Exception as error:
                self.close_error = self.close_error or {"reason": str(error), "exception_type": type(error).__name__}
        sidecars = {}
        database = self.runtime_admission.database_path
        for suffix in (("-journal", "-wal", "-shm") if self.owner is not None else ()):
            path = database.with_name(database.name + suffix)
            try:
                present = path.exists()
                row = {"present": present, "bytes": path.stat().st_size if present else None}
                if present and suffix == "-journal":
                    with path.open("rb") as stream:
                        row["first_eight_bytes_hex"] = stream.read(8).hex()
                sidecars[suffix] = row
            except Exception as error:
                sidecars[suffix] = {"status": "unavailable", "reason": str(error)}
        return {"operation": "existing_original_owner_close", "effects": self.effects(),
                "owner_close_returned": None if self.owner is None else self.owner._close_returned,
                "owner_close_unknown": None if self.owner is None else self.owner._close_unknown,
                "input_descriptors_closed": self.inputs_closed, "close_error": self.close_error,
                "sidecars_after_normal_close": sidecars}
