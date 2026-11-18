"""Actual agent clients/parsers over HTTP, with deterministic fixture responses.

This verifies orchestration, not a real model's scientific ability.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from agents import Architect, Critic, Matcher, Scout
from agents.base import AgentOutputError
from core.config import build_llm_config_from_input
from core.reproducibility import build_research_record, verify_research_record
from core.schema import ResearchReport
from main import run_pipeline


@pytest.mark.parametrize("invalid_extraction", [False, True])
def test_two_domain_agents_to_verifiable_record(invalid_extraction: bool) -> None:
    calls: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            system = payload["messages"][0]["content"]
            user = payload["messages"][-1]["content"]
            result: dict[str, Any]
            if "You are the Scout" in system:
                prefix = "a" if "hydraulic" in user else "b"
                calls.append("scout_" + prefix)
                result = {
                    "nodes": [
                        {"id": prefix + "1", "label": "Driver", "node_type": "STRUCTURE"},
                        {"id": prefix + "2", "label": "Flow", "node_type": "FUNCTION"},
                    ],
                    "edges": [
                        {"source": prefix + "1", "target": prefix + "2", "relation": "drives"}
                    ],
                }
            elif "You are the Matcher" in system:
                calls.append("matcher")
                result = {
                    "graph_a_id": "source",
                    "graph_b_id": "target",
                    "node_matches": [
                        {"source_id": "a1", "target_id": "b1", "reasoning": "driving potential"},
                        {"source_id": "a2", "target_id": "b2", "reasoning": "transport"},
                    ],
                    "score": 0.8,
                }
            elif "You are the Critic" in system:
                calls.append("critic")
                result = {"is_consistent": True, "issues": [], "confidence": 0.8}
            else:
                calls.append("architect")
                result = {
                    "summary": "Candidate transport analogy",
                    "findings": ["Driver-flow correspondence"],
                    "recommendation": "Check constitutive laws before transfer",
                    "action_plan": {},
                }
            if invalid_extraction and "You are the Scout" in system:
                result["nodes"][0]["node_type"] = "UNKNOWN"
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(
                json.dumps(
                    {
                        "id": "fixture",
                        "object": "chat.completion",
                        "created": 1,
                        "model": payload["model"],
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": json.dumps(result)},
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
                    }
                ).encode()
            )

        def log_message(self, format: str, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        config = build_llm_config_from_input(
            "", f"http://127.0.0.1:{server.server_port}/v1", "fixture-model", provider="local"
        )

        def execute() -> ResearchReport:
            return run_pipeline(
                "hydraulic pressure drives water flow",
                target_text="electric voltage drives current",
                scout=Scout(config),
                matcher=Matcher(config),
                critic=Critic(config),
                architect=Architect(config),
            )

        if invalid_extraction:
            with pytest.raises(AgentOutputError, match="ontology type"):
                execute()
            assert calls == ["scout_a"]
            return
        report = execute()
        assert calls == ["scout_a", "scout_b", "matcher", "critic", "architect"]
        assert report.hypothesis.is_consistent
        assessment = verify_research_record(build_research_record(report))
        assert assessment["preservation"] == 1.0
        assert report.properties["graph_a"] != report.properties["graph_b"]
    finally:
        server.shutdown()
        server.server_close()
        worker.join()
