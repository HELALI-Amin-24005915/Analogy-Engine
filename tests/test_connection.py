"""Exercise the actual HTTP clients against a local protocol fixture, without secrets."""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import autogen
import pytest

from core.config import build_llm_config_from_input
from core.connection import ConnectionCheckError, check_connection


@pytest.fixture
def chat_server() -> Iterator[tuple[str, list[dict[str, Any]], list[int]]]:
    requests: list[dict[str, Any]] = []
    status = [200]

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append({"path": self.path, "body": payload})
            self.send_response(status[0])
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            if status[0] != 200:
                self.wfile.write(b'{"error":{"message":"private-secret","type":"error"}}')
                return
            if self.path.endswith("/messages"):
                self.wfile.write(
                    json.dumps(
                        {
                            "id": "test",
                            "type": "message",
                            "role": "assistant",
                            "model": payload["model"],
                            "content": [{"type": "text", "text": "OK"}],
                            "stop_reason": "end_turn",
                            "stop_sequence": None,
                            "usage": {"input_tokens": 3, "output_tokens": 1},
                        }
                    ).encode()
                )
                return
            self.wfile.write(
                json.dumps(
                    {
                        "id": "test",
                        "object": "chat.completion",
                        "created": 1,
                        "model": payload["model"],
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": "OK"},
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {"prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4},
                    }
                ).encode()
            )

        def log_message(self, format: str, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1", requests, status
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


def test_connection_probe_uses_configured_model(
    chat_server: tuple[str, list[dict[str, Any]], list[int]],
) -> None:
    url, requests, _ = chat_server
    config = build_llm_config_from_input("", url, "local-model", provider="local")
    assert "verified" in check_connection(config)
    assert requests[0]["path"] == "/v1/chat/completions"
    assert requests[0]["body"]["model"] == "local-model"


def test_autogen_can_chat_with_local_protocol(
    chat_server: tuple[str, list[dict[str, Any]], list[int]],
) -> None:
    url, requests, _ = chat_server
    config = build_llm_config_from_input("", url, "local-model", provider="local")
    agent = autogen.AssistantAgent(name="probe", llm_config=config)
    reply = agent.generate_reply(messages=[{"role": "user", "content": "OK?"}])
    assert reply == "OK"
    assert requests[0]["path"] == "/v1/chat/completions"


@pytest.mark.parametrize("code", [401, 403, 404, 429, 500])
def test_probe_hides_provider_error_details(
    chat_server: tuple[str, list[dict[str, Any]], list[int]], code: int
) -> None:
    url, _, status = chat_server
    status[0] = code
    config = build_llm_config_from_input("", url, "local-model", provider="local")
    with pytest.raises(ConnectionCheckError) as error:
        check_connection(config)
    assert "private-secret" not in str(error.value)


def test_anthropic_probe_and_autogen_use_messages_protocol(
    chat_server: tuple[str, list[dict[str, Any]], list[int]],
) -> None:
    url, requests, _ = chat_server
    config = build_llm_config_from_input(
        "test-key", url.removesuffix("/v1"), "claude-test", provider="anthropic"
    )
    assert "verified" in check_connection(config)
    agent = autogen.AssistantAgent(name="native_probe", llm_config=config)
    reply = agent.generate_reply(messages=[{"role": "user", "content": "OK?"}])
    assert reply == "OK"
    assert all(request["path"] == "/v1/messages" for request in requests)
    assert all(request["body"]["model"] == "claude-test" for request in requests)
