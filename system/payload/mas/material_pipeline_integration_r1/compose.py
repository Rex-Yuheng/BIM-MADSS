"""Composition after the original eight-role Owner has been created once.

This is an explicit installation entry, never an import/startup fallback. It
borrows only exact in-memory instance entries named by the Root input policy.
The original Store and original startup/recovery remain with the old Owner.
"""
from contextlib import ExitStack

from .admission import MaterialPipelineAdmission, need
from .journal import OriginalStoreOptimizationJournal, canonical, require_hash
from .service import MaterialPipelineOwnerService, unavailable


def _existing_entry_for_input(*, original, row):
    """Borrow the exact Root-bound entry; no capture is a persistence input.

    Wall states are a restored capture cache. The preserved original entry
    already exists even when that cache has no current publication. Its
    qualified for_scope seam only returns an existing view over the same Store.
    This narrow bridge covers the preserved historical instance only; other
    instances still require their own existing matching wall state.
    """
    instance, scope = row.get("component_instance_id"), row.get("owner_scope")
    state = original._wall_owner._walls.get(instance)
    if state is not None:
        entry = state._entry
    else:
        views = original._wall_owner._views
        first = views.admission.policy.get("multiwall_scope", {}).get("preserved_first_wall", {})
        instances = [item for item in original.authority.policy.get("instance_scopes", [])
            if item.get("instance_id") == instance]
        need(len(instances) == 1 and first.get("wall_unique_id") == instance
             and type(scope) is dict and scope == views.original.project.get("scope"),
             "MATERIAL_PIPELINE_EXACT_ORIGINAL_INSTANCE_SCOPE_REQUIRED")
        entry = views.for_scope(scope)
    need(entry.project["scope"] == scope,
         "MATERIAL_PIPELINE_EXACT_ORIGINAL_INSTANCE_SCOPE_REQUIRED")
    return entry


def compose_after_original_owner(*, original, existing_resource_limits=None):
    from eight_agent_runtime_r1.service import AgentRunOwnerService, UnavailableAgentRunOwnerService
    if type(original) is UnavailableAgentRunOwnerService:
        # Recovery failure belongs to the optional Agent layer. Keep the
        # already-open deterministic Owner; do not admit dependent tools.
        service = MaterialPipelineOwnerService(original=original)
        service.public_pipeline_status = unavailable(original.reason)
        return service
    need(type(original) is AgentRunOwnerService,
         "MATERIAL_PIPELINE_GENUINE_ORIGINAL_AGENT_SERVICE_REQUIRED")
    authority = None
    broker = None
    service = None
    service_construction_started = False
    try:
        original._serial()
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with ExitStack() as pending_admission:
            with protected_admission_replay():
                qualified = MaterialPipelineAdmission(existing_authority=original.authority,
                    capability=original.authority.capability).load()
                pending_admission.callback(qualified.close)
            # Transfer custody only after the native Source exit check passes.
            authority = qualified
            pending_admission.pop_all()
        journals = {}
        rows = (authority.policy.get("accepted_optimization_inputs", []) +
                authority.policy.get("accepted_lifecycle_inputs", []))
        rows += [{**row, "input_sha256": row["identity"]["command_sha256"]}
            for row in authority.policy.get("accepted_material_intakes", [])]
        for row in rows:
            require_hash(row["input_sha256"])
            instance = row.get("component_instance_id")
            need(type(instance) is str and bool(instance),
                 "MATERIAL_PIPELINE_EXACT_INPUT_INSTANCE_REQUIRED")
            entry = _existing_entry_for_input(original=original, row=row)
            key = row["input_sha256"]
            if key in journals:
                need(journals[key].entry is entry,
                     "MATERIAL_PIPELINE_INPUT_HASH_OWNER_SCOPE_CONFLICT")
            else:
                journals[key] = OriginalStoreOptimizationJournal(existing_original_entry=entry,
                    authority=authority, capability=authority.capability)
        # The installation supplies any stricter already-existing process cap.
        # This one broker is subsequently injected into intake/Owner/optimization.
        from material_pipeline_r1.resources import SharedResourceBroker, ResourceUnavailable
        broker = SharedResourceBroker(existing_limits=existing_resource_limits)
        service_construction_started = True
        service = MaterialPipelineOwnerService(original=original, authority=authority,
            journals_by_input=journals, shared_broker=broker)
        # Handoff the already-created current application Entry, not a scope
        # supplied in an upload. Ordinary project-brief upload does not create
        # such an Entry. Ambiguous sessions remain unavailable until an actual
        # Owner session event calls attach_verified_session explicitly.
        if authority.policy.get("user_data_package_import"):
            from .registered_source_aliases_r1 import bind_original_owner_controller
            bind_original_owner_controller(service)
            entries_by_mode = {}
            for journal in journals.values():
                mode = journal.entry.project["scope"]["mode_id"]
                entries_by_mode.setdefault(mode, {})[id(journal.entry)] = journal.entry
            for entries in entries_by_mode.values():
                if len(entries) == 1:
                    service.user_data_packages.attach_verified_session(next(iter(entries.values())))
        if authority.policy.get("accepted_portable_preparations"):
            # Only retain a controller. No selection, package or worker is
            # prepared until an explicit original serial command is received.
            from .portable_preparation_bridge_r1 import PortablePreparationController
            service.portable_controller = PortablePreparationController(service=service)
            service.public_portable_preparations = {}
        from .intake_operations import OriginalStoreMaterialIntakeOperations
        service.material_intake_operations = {}
        for row in authority.policy.get("accepted_material_intakes", []):
            identity = row["identity"]
            need(identity["request_id"] not in service.material_intake_operations,
                 "MATERIAL_PIPELINE_DUPLICATE_MATERIAL_INTAKE_REQUEST")
            service.material_intake_operations[identity["request_id"]] = OriginalStoreMaterialIntakeOperations(
                journal=journals[identity["command_sha256"]])
            if row.get("schema_version") == "mas-original-existing-custody-store-owner-binding/1.0":
                try:
                    from .grain_intake_ports_v3 import create_root_existing_custody_store_port
                    service.existing_custody_store_ports[identity["request_id"]] = create_root_existing_custody_store_port(
                        original_owner=original, journal=journals[identity["command_sha256"]],
                        operation_port=service.material_intake_operations[identity["request_id"]],
                        shared_broker=broker, request_id=identity["request_id"])
                except (ValueError, KeyError, OSError, ImportError, ResourceUnavailable) as error:
                    service.material_grain_unavailable[identity["request_id"]] = str(error)
                continue  # No package read, registration, copy or promotion at startup.
            if row.get("schema_version") != "mas-original-grain-intake-owner-binding/3.0":
                continue  # Existing v2 rows never acquire new execution behavior.
            ports = grain_owner = None
            try:
                from .grain_intake_ports_v3 import create_root_grain_intake_ports
                from material_pipeline_r1.transaction_owner_v3 import create_material_grain_intake_owner
                ports = create_root_grain_intake_ports(
                    original_owner=original,
                    journal=journals[identity["command_sha256"]],
                    operation_port=service.material_intake_operations[identity["request_id"]],
                    shared_broker=broker, request_id=identity["request_id"])
                grain_owner = create_material_grain_intake_owner(selection=ports.selection,
                    shared_broker=broker, authority_port=ports.authority,
                    validator_port=ports.validator, original_operations=ports.original_operations)
                service.material_grain_ports[identity["request_id"]] = ports
                service.material_grain_owners[identity["request_id"]] = grain_owner
            except (ValueError, KeyError, OSError, ImportError, ResourceUnavailable) as error:
                # A missing new qualification stops this entry, not existing
                # diagnostics or the original deterministic Path A Owner.
                if grain_owner is not None:
                    grain_owner.close()
                if ports is not None:
                    ports.close()
                service.material_grain_unavailable[identity["request_id"]] = str(error)
        # Restore only this extension's already-saved, currently bound records.
        # This runs once on the original Owner thread before HTTP publication;
        # it creates no Store, operation, task or optimizer driver.
        service.restore_saved_publications()
        return service
    except BaseException as error:
        # Fatal native refusals can now occur at nested authorization exits.
        # Release every acquired resource before propagating the refusal.
        with ExitStack() as cleanup:
            if authority is not None:
                cleanup.callback(authority.close)
            if service is not None:
                portable_close = getattr(service, "close_portable_preparations_after_broker", None)
                if portable_close is not None:
                    cleanup.callback(portable_close)
            if broker is not None:
                cleanup.callback(broker.close)
            if service is not None:
                cleanup.callback(service.close_material_grain_resources)
        if not isinstance(error, (ValueError, KeyError, OSError)) or (service_construction_started and service is None):
            # A partial constructor may already own the assessment singleton.
            # Preserve its first error; never attempt a second constructor.
            raise
        if service is None:
            service = MaterialPipelineOwnerService(original=original)
        else:
            # Keep the original facade/Owner but discard every closed binding.
            service.pipeline_authority = service.shared_broker = None
            service._journals.clear()
            service.material_intake_operations.clear()
            packages = service.user_data_packages
            packages.ports.clear()
            packages.operation_ports.clear()
            packages._active_sessions.clear()
            packages.public_capabilities = {**packages.public_capabilities,
                "status": "unavailable", "mode_ids": [], "import_available": False,
                "recover_available": False, "missing_requirements": [str(error)],
                "recent_operations": []}
            lifecycle = service.lifecycle_cost
            lifecycle.ports.clear()
            lifecycle.operation_ports.clear()
            lifecycle.resolved_service_cache.clear()
            from .lcc_contracts_r1 import unavailable_read
            for kind in ("capabilities", "events", "results"):
                setattr(lifecycle, "public_" + kind, unavailable_read(kind, str(error)))
        service.public_pipeline_status = unavailable(str(error))
        return service


def publish_on_existing_server(*, server, service):
    """No listen/start call: publish on the one already-composed server."""
    from .transport import MaterialPipelineHttpServer
    need(isinstance(server, MaterialPipelineHttpServer) and type(service) is MaterialPipelineOwnerService,
         "MATERIAL_PIPELINE_EXACT_EXISTING_COMPOSITION_REQUIRED")
    server.publish_agents(service)
    server.publish_pipeline(service)
    # Canonical return is an installation observation, not a qualification.
    return canonical(service.public_pipeline_status)
