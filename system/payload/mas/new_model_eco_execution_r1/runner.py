"""Future owner successor: same multiwall lifecycle, queue, ports and Store.

No actions occur at import. The original main function remains the only owner
and Store constructor. ECO qualification is optional for ENV; it is retained
before startup when actually bound, and checked again inside every ECO command.
"""
from .admission import CurrentDesignECOAdmission
from .inputs import canonical
from .service import _MultiWallECOOwnerService
from .transport import CurrentDesignECOHttpServer, drain_one_on_owner


def main(argv=None):
    from new_model_multiwall_r1 import runner as original
    admission, reason = CurrentDesignECOAdmission(), None
    try:
        admission.load()
        admission.replay()
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        reason = str(error)
        admission.close()
        admission = None
    print(canonical({"operation": "current_design_ECO_preflight", "status": "unavailable" if reason else "accepted_exact_owner_use",
        "reason": reason, "admission": admission.receipt() if admission is not None else None,
        "Store_constructor_calls": 0, "ENV_calls": 0, "ECO_calls": 0, "listeners_started": 0}).decode("utf-8"), flush=True)
    prior = original._MultiWallOwnerService, original.CurrentDesignHttpServer, original.drain_one_on_owner
    state = {}

    def fixed_service(**kwargs):
        service = _MultiWallECOOwnerService(**kwargs, eco_admission=admission, eco_unavailable_reason=reason)
        state["service"] = service
        return service

    original._MultiWallOwnerService = fixed_service
    original.CurrentDesignHttpServer = CurrentDesignECOHttpServer
    original.drain_one_on_owner = drain_one_on_owner
    try:
        return original.main(argv)
    finally:
        original._MultiWallOwnerService, original.CurrentDesignHttpServer, original.drain_one_on_owner = prior
        if state.get("service") is not None:
            state["service"].close_eco_custody()
        if admission is not None:
            admission.close()


if __name__ == "__main__":
    raise SystemExit(main())
