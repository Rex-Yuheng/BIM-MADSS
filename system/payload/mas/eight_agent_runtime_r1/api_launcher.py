"""Versioned launcher for the one existing ASGI service."""
def main():
    from pathlib import Path
    import sys
    runtime = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(runtime / "mas"))
    sys.path.insert(0, str(runtime / "standalone_r1"))
    from api_launcher import serve_app
    from eight_agent_runtime_r1.api import create_app
    state = runtime / "business_state_r1"
    if not (state / "project-context.json").is_file():
        raise RuntimeError("EXISTING_FIXED_PROJECT_INPUT_STATE_REQUIRED")
    serve_app(create_app(runtime_root=state))


if __name__ == "__main__":
    main()
