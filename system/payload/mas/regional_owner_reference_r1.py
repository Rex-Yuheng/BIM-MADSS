"""Versioned reference-reader bridge on the existing serial Owner guard.

Retains the original Context111, regional reader and frozen policy/result bytes.
The new code must itself be pinned in the current Root common runtime vector.
Only the genuine DemoContextAdmission capability can arm one immutable regional
read; this is never a second project Store, price application or state choice.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import copy
import os
from pathlib import Path
import sqlite3
import threading

import regional_price_runtime_r1 as original
from new_model_execution_candidate_r1.inputs import WORKSPACE, document, need, pin

_INSTALLED = None
_READ = ContextVar("mas_owner_regional_immutable_reference_read_r1", default=None)


def _current_source_binding(admission):
    """Current Root code qualification, independent of frozen Context111."""
    gate = admission.common_read
    vector = document(gate.read(gate.admission["runtime_vector_ref"]))
    source_path = Path(__file__).resolve()
    need(source_path.is_relative_to(WORKSPACE), "REGIONAL_REFERENCE_BRIDGE_SOURCE_OUTSIDE_WORKSPACE")
    name = source_path.relative_to(WORKSPACE).as_posix()
    matches = [ref for ref in vector["files"] if ref.get("relative_path") == name]
    if len(matches) != 1:
        return None
    raw = gate.read(matches[0])
    need(pin(source_path.read_bytes()) == pin(raw), "REGIONAL_REFERENCE_BRIDGE_CURRENT_SOURCE_CHANGED")
    return copy.deepcopy(matches[0])


def _geographic_request_refusal(request, identity):
    if (type(request) is not dict or set(request) != set(original.IDENTITY_KEYS) | {"selection"}
            or any(request.get(key) != identity.get(key) for key in original.IDENTITY_KEYS)):
        return "context_binding_mismatch"
    selection = request["selection"]
    if (type(selection) is not dict
            or set(selection) != {"state_name", "coarse_state_estimate_explicitly_selected"}
            or type(selection["state_name"]) is not str or not selection["state_name"]):
        return "location_unavailable"
    if selection["coarse_state_estimate_explicitly_selected"] is not True:
        return "unapproved_granularity_fallback"
    return None


class _RegionalReferenceBridge:
    def __init__(self, admission):
        self.admission, self.thread = admission, threading.get_ident()
        self.source_ref = _current_source_binding(admission)
        self.original_lookup = original.lookup_on_owner

    def _qualified_capability(self):
        capability = original._OWNER.get()
        if type(capability) is not original._OwnerCapability:
            return None
        need(threading.get_ident() == self.thread, "REGIONAL_REFERENCE_ORIGINAL_OWNER_THREAD_REQUIRED")
        self.admission.replay()
        capability.replay()
        need(Path(capability.root) == WORKSPACE
             and capability.admission.port.base_gate().admission["current_binding"]
                 == self.admission.common_read.admission["current_binding"],
             "REGIONAL_REFERENCE_CURRENT_OWNER_BINDING_CHANGED")
        return capability

    @contextmanager
    def _read_scope(self, capability):
        need(self.source_ref is not None and self._qualified_capability() is capability,
             "REGIONAL_REFERENCE_CURRENT_SOURCE_NOT_ROOT_BOUND")
        ref = capability.binding["members"]["database"]
        need((ref["bytes"], ref["sha256"]) == original.MEMBER_PINS["database"]
             and "state_factor_lookup" in capability.binding["allowed_uses"],
             "REGIONAL_REFERENCE_EXACT_ADMITTED_DATABASE_REQUIRED")
        path = Path(capability.root) / ref["relative_path"]
        permit = {"bridge": self, "capability": capability, "path": path,
            "uri": path.as_uri() + "?mode=ro&immutable=1", "connection_issued": False,
            "handle_pending": False}
        need(_READ.get() is None, "REGIONAL_REFERENCE_NESTED_READ_SCOPE_REFUSED")
        token = _READ.set(permit)
        try:
            yield
        finally:
            _READ.reset(token)

    def lookup_on_owner(self, *, request, eligibility):
        """No state inference; unchanged reader supplies any geographic fact."""
        unavailable = original._unavailable if eligibility else original._lookup_unavailable
        try:
            capability = self._qualified_capability()
            if capability is None:
                return unavailable("library_not_admitted", fixture=False)
            if type(request) is not dict or any(request.get(key) != capability.identity.get(key)
                                               for key in original.IDENTITY_KEYS):
                return unavailable("context_binding_mismatch", fixture=False)
            if not eligibility:
                refusal = _geographic_request_refusal(request, capability.identity)
                if refusal:
                    return unavailable(refusal, fixture=False)
            if self.source_ref is None:
                return unavailable("owner_reference_database_read_not_bound", fixture=False)
            with self._read_scope(capability):
                return self.original_lookup(request=request, eligibility=eligibility)
        except (ValueError, KeyError, TypeError, AttributeError, OSError, RuntimeError):
            return unavailable("owner_reference_database_read_not_bound", fixture=False)

    def allows_event(self, event, args):
        """Only this retained, synchronous normal reader may open its exact DB."""
        permit = _READ.get()
        if (permit is None or permit["bridge"] is not self or self.source_ref is None
                or threading.get_ident() != self.thread
                or original._OWNER.get() is not permit["capability"]):
            return False
        if self._qualified_capability() is not permit["capability"]:
            return False
        if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.path.abspath(os.fsdecode(args[0])))
            mode = args[1] if len(args) > 1 else None
            flags = args[2] if len(args) > 2 and type(args[2]) is int else -1
            writes = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND | getattr(os, "O_TEMPORARY", 0)
            return path == permit["path"] and mode == "r" and flags >= 0 and not flags & writes
        if event == "sqlite3.connect":
            if args != (permit["uri"],) or permit["connection_issued"]:
                return False
            permit["connection_issued"], permit["handle_pending"] = True, True
            return True
        if event == "sqlite3.connect/handle":
            if not permit["handle_pending"] or len(args) != 1 or type(args[0]) is not sqlite3.Connection:
                return False
            permit["handle_pending"] = False
            return True
        return False


def install_regional_reference_bridge(*, admission):
    """Called once by the qualified normal guard; never takes an HTTP DTO."""
    global _INSTALLED
    from new_model_multiwall_r1.admission import NewModelAdmission
    need(type(admission) is NewModelAdmission and _INSTALLED is None,
         "REGIONAL_REFERENCE_EXACT_CURRENT_GUARD_OWNER_REQUIRED")
    admission.replay()
    bridge = _RegionalReferenceBridge(admission)
    original.lookup_on_owner = bridge.lookup_on_owner
    _INSTALLED = bridge
    return bridge
