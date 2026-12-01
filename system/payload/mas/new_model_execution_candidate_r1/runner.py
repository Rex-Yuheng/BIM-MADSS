"""Original serial owner lifecycle plus one fixed current-design queue.

The original persistence runner still owns construction, mutexes, shutdown,
old R5 recovery, its two listeners and the single original Store. This sibling
only interleaves current-design commands on that same main thread. No original
Source file or database schema is replaced. No listener starts at import time.
"""
from __future__ import annotations

import copy
import queue
import sys

from .admission import NewModelAdmission
from .inputs import canonical, need
from .service import _CurrentDesignOwnerService
from .transport import CurrentDesignHttpServer, drain_one_on_owner


class _SerialInterleave:
    def __init__(self, original_queue, state):
        self._original, self._state = original_queue, state

    def put_nowait(self, value):
        return self._original.put_nowait(value)

    def get(self, block=True, timeout=None):
        service = self._state.get("service")
        server = self._state.get("server")
        if service is not None and server is not None and drain_one_on_owner(server=server, service=service):
            # The retained runner's queue.Empty path continues its normal watch
            # loop. No legacy Start B command is manufactured for a new A call.
            raise queue.Empty
        return self._original.get(block=block, timeout=timeout)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    need("--run" not in argv or "--watch" in argv, "CURRENT_DESIGN_SERIAL_OWNER_REQUIRES_WATCH_LIFECYCLE")
    admission = NewModelAdmission()
    try:
        admission.load()
        admission.replay()
    except Exception as error:
        admission.close()
        print(canonical({"operation": "current_design_owner_preflight", "status": "unavailable",
            "reason": str(error), "Store_constructor_calls": 0, "ENV_calls": 0, "ECO_calls": 0,
            "Host_calls": 0, "listeners_started": 0}).decode("utf-8"), flush=True)
        return 2
    print(canonical({"operation": "current_design_owner_preflight", "status": "accepted_exact_owner_use",
        "admission": admission.receipt(), "Store_constructor_calls": 0, "listeners_started": 0}).decode("utf-8"), flush=True)
    from path_b_start_freeze_r1 import runner_persistence_r1 as original
    from path_b_start_freeze_r1.owner_store import LocalProjectPathBFreezeEntry
    original_project = original.ExistingProjectReports
    original_transport = original.PersistenceFreezeHttpServer
    original_live = original.LiveStatusServer
    original_emit = original.emit
    original_guard = original.install_existing_project_guard
    state = {"service": None, "server": None}

    class SharedProject(original_project):
        def open(self):
            value = super().open()
            if self.reason is None and self.entry is not None:
                admission.replay()
                service = _CurrentDesignOwnerService(existing_original_entry=self.entry, normal_loader=self.loader,
                    freeze_entry=LocalProjectPathBFreezeEntry(existing_original_entry=self.entry), admission=admission)
                state["service"] = service
                state["server"].publish(canonical(service.read_transport()), status=503)
            return value

    class SharedTransport(original_transport):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.current_design = CurrentDesignHttpServer()
            self.commands = _SerialInterleave(self.commands, state)
            state["server"] = self.current_design

        def start(self):
            # Every exclusive listener binds before the retained runner opens
            # its one Store. A failed new bind cannot consume a constructor.
            self.current_design.start()
            try:
                super().start()
            except BaseException:
                self.current_design.close()
                raise

        def close(self):
            try:
                self.current_design.close()
            finally:
                super().close()

    class ScopedLive(original_live):
        def publish(self, observation):
            observation = copy.deepcopy(observation)
            observation.setdefault("effects", {})["legacy_read_scope"] = "unchanged_R5_original_results_only"
            service = state.get("service")
            if service is not None:
                observation["effects"]["current_design_owner"] = dict(service.observations)
            return super().publish(observation)

    def scoped_emit(value):
        value = copy.deepcopy(value)
        value["retained_runner_observation_scope"] = "R5_original_freeze_and_original_ECO_persistence"
        if state.get("service") is not None:
            value["current_design_owner_observations"] = dict(state["service"].observations)
        original_emit(value)

    original.ExistingProjectReports = SharedProject
    original.PersistenceFreezeHttpServer = SharedTransport
    original.LiveStatusServer = ScopedLive
    original.emit = scoped_emit
    from .guard import install_current_design_guard
    def owner_guard(*, report_output_pins=None):
        return install_current_design_guard(admission=admission, report_output_pins=report_output_pins)
    original.install_existing_project_guard = owner_guard
    try:
        # This is the sole Store-constructing lifecycle. Its normal-stop path
        # retains all descriptors if the original owner close is unconfirmed.
        return original.main(argv)
    finally:
        original.ExistingProjectReports = original_project
        original.PersistenceFreezeHttpServer = original_transport
        original.LiveStatusServer = original_live
        original.emit = original_emit
        original.install_existing_project_guard = original_guard
        admission.close()


if __name__ == "__main__":
    raise SystemExit(main())
