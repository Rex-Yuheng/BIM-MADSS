"""Read-only native capture entry; material editing belongs to native Revit transfer."""
from .canonical_capture import capture_component

ACTIONS = ('capture',)


def run(*, session, catalogue, action, request, source_guard):
    if action not in ACTIONS:
        raise ValueError('NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER')
    if set(request)!={'plan'}:
        raise ValueError('UNIFIED_NATIVE_CLOSED_ACTION_REQUEST_REQUIRED')
    plan=request['plan'];scope=plan.get('assessment_scope') or {}
    if scope.get('native_document_unique_id')!=plan['target']['document_unique_id']:
        raise ValueError('CANONICAL_ACCEPTED_SCOPE_NATIVE_DOCUMENT_MISMATCH')
    session.replay()
    def guard(current):
        session.replay();source_guard(current)
    result=capture_component(original_host=session.modules['host'],catalogue=catalogue,plan=plan,source_guard=guard)
    session.replay()
    return result
