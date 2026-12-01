"""Borrow the selected current context authority; a gap stays local to inputs."""
from .context.context_transport import ProjectDataOwnerService, SAVE_OPERATION, unavailable
from .context.project_context import canonical


class _UnavailableProjectDataService:
    def __init__(self, original, reason):
        self.original = original
        self.pipeline_publication_service = original
        self.project_data_context = unavailable(reason)

    def __getattr__(self, name):
        return getattr(self.original, name)

    def handle(self, operation, payload):
        if operation == SAVE_OPERATION:
            return 503, canonical(self.project_data_context)
        return self.original.handle(operation, payload)


def compose_project_data(*, original, original_entry, defer_assessment=False):
    authority = original.pipeline_authority
    try:
        if authority is None:
            raise ValueError("UNIFIED_PROJECT_CONTEXT_SELECTED_ROOT_AUTHORITY_REQUIRED")
        authority.replay()
        scope = authority.policy.get("canonical_assessment_scope") or {}
        from eco_result_persistence_r1.owner_store import LocalProjectECOResultEntry
        context_owner = LocalProjectECOResultEntry(existing_original_entry=original_entry)
        service = ProjectDataOwnerService(original=original, original_entry=context_owner, admission=authority,
            assessment_session_id=scope.get("assessment_session_id"))
        service.pipeline_publication_service = original
    except (ValueError, OSError) as error:
        service = _UnavailableProjectDataService(original, str(error))
    controller = getattr(original, "canonical_assessment", None)
    if controller is not None:
        controller.context_view = service.project_data_context
        if defer_assessment:
            controller.defer_project_assessment()
        else:
            controller.restore()
    return service
