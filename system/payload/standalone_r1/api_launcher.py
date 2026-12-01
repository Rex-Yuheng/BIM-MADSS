"""Existing API server and owned-stdin shutdown, including its SSE relays."""
from __future__ import annotations

from pathlib import Path
import sys
import threading


def serve_app(app, *, port=44919):
    import uvicorn
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False))

    def normal_close():
        relay = getattr(app.state, "project_clients_transport", None)
        if relay is not None:
            # Uvicorn waits for streaming responses before lifespan shutdown.
            # Close API-owned observation sockets first; no task is cancelled.
            relay.request_close()
        server.should_exit = True

    def observe_owned_stdin():
        for line in sys.stdin:
            if line.rstrip("\r\n") == "stop-project-context-api":
                normal_close()
                return
        normal_close()

    threading.Thread(target=observe_owned_stdin, daemon=True).start()
    server.run()


def main():
    runtime = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(runtime / "mas"))
    from eco_persistence_api_r1 import create_app
    state = runtime / "business_state_r1"
    if not state.is_dir() or not (state / "project-context.json").is_file():
        raise RuntimeError("EXISTING_FIXED_PROJECT_INPUT_STATE_REQUIRED")
    serve_app(create_app(runtime_root=state))


if __name__ == "__main__":
    main()
