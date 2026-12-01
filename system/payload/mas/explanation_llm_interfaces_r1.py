"""Preparation-only explanation providers; neither route starts inference.

Codex app-server is an official local stdio/JSON-RPC route for a managed
ChatGPT login. Its account and model access remain unverified in this build.
General Responses API usage retains its own Platform API-key authentication.
"""
from standard_capabilities import OpenAIResponsesAdapter


OFFICIAL_SOURCES = (
    "https://developers.openai.com/codex/app-server",
    "https://developers.openai.com/codex/auth",
    "https://github.com/openai/codex/tree/main/codex-rs/app-server",
    "https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations",
)


def prepare_explanation(*, provider, model, input_text, instructions=None,
                        max_output_tokens=None, thread_id=None):
    if provider not in ("codex_app_server", "openai_responses_api"):
        raise ValueError("LLM_PROVIDER_UNSUPPORTED")
    if type(model) is not str or not model.strip():
        raise ValueError("LLM_MODEL_REQUIRED")
    if type(input_text) is not str or not input_text.strip():
        raise ValueError("LLM_INPUT_REQUIRED")
    base = {"schema_version": "mas-explanation-provider-preparation/1.0",
        "provider": provider, "execution_enabled": False, "transport_started": False,
        "remote_call_performed": False, "credential_read_performed": False,
        "current_account_access": "unverified", "scientific_decision_created": False,
        "original_store_write_performed": False}
    if provider == "openai_responses_api":
        return {**base, "authentication": "separate_OpenAI_Platform_API_key",
            "prepared_request": OpenAIResponsesAdapter().prepare(model=model, input_text=input_text,
                instructions=instructions, max_output_tokens=max_output_tokens)}
    if type(thread_id) is not str or not thread_id.strip():
        raise ValueError("CODEX_RPC_THREAD_ID_REQUIRED")
    if max_output_tokens is not None:
        raise ValueError("CODEX_RPC_MAX_OUTPUT_TOKENS_UNSUPPORTED")
    if instructions is not None:
        raise ValueError("CODEX_RPC_INSTRUCTIONS_REQUIRE_EXPLICIT_THREAD_CONFIGURATION")
    return {**base, "authentication": "Codex_managed_ChatGPT_login",
        "command_template": ["codex", "app-server", "--stdio"],
        "transport": "stdio_JSON_RPC_newline_delimited",
        "handshake_and_auth_probe": [
            {"method": "initialize", "id": 0, "params": {"clientInfo": {
                "name": "bimmas_explanation", "title": "BIMMAS explanation", "version": "1.0"}}},
            {"method": "initialized", "params": {}},
            {"method": "account/read", "id": 1, "params": {"refreshToken": False}}],
        "prepared_turn": {"method": "turn/start", "id": 2, "params": {
            "threadId": thread_id, "model": model,
            "input": [{"type": "text", "text": input_text}]}},
        "thread_created": False, "turn_started": False,
        "limits": ["Local app-server authentication is not an API key for arbitrary Responses calls.",
            "Existing login and selected-model entitlement were not probed or verified.",
            "Official app-server auth guidance excludes commercial or hosted services; evaluate Sign in with ChatGPT or the API route for that use.",
            "A future executor needs its own exact owner binding and read-only explanation/tool policy."]}


def execute_explanation(*_args, **_kwargs):
    raise ValueError("LLM_EXECUTION_DISABLED")
