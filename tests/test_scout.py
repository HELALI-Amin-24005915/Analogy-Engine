"""Graph extraction must not invent ontology or silently repair broken references."""

import json
from typing import Any

import pytest

from agents.base import AgentOutputError
from agents.scout import Scout


def graph_payload() -> dict[str, Any]:
    return {
        "nodes": [
            {"id": "a", "label": "pressure driver", "node_type": "STRUCTURE"},
            {"id": "b", "label": "flow", "node_type": "FUNCTION"},
        ],
        "edges": [{"source": "a", "target": "b", "relation": "drives"}],
    }


@pytest.mark.parametrize(
    "kind",
    [
        "missing_type",
        "unknown_type",
        "duplicate_id",
        "dangling_edge",
        "empty_label",
        "empty_relation",
        "missing_edges",
    ],
)
def test_invalid_extraction_is_rejected(kind: str) -> None:
    payload = graph_payload()
    if kind == "missing_type":
        del payload["nodes"][0]["node_type"]
    elif kind == "unknown_type":
        payload["nodes"][0]["node_type"] = "UNKNOWN"
    elif kind == "duplicate_id":
        payload["nodes"][1]["id"] = "a"
    elif kind == "dangling_edge":
        payload["edges"][0]["target"] = "invented"
    elif kind == "empty_label":
        payload["nodes"][0]["label"] = " "
    elif kind == "empty_relation":
        payload["edges"][0]["relation"] = " "
    else:
        del payload["edges"]
    with pytest.raises(AgentOutputError):
        object.__new__(Scout)._parse_graph_response(json.dumps(payload))


def test_valid_labels_are_formatted_without_changing_type() -> None:
    result = object.__new__(Scout)._parse_graph_response(json.dumps(graph_payload()))
    assert result.nodes[0].label == "PressureDriver"
    assert result.nodes[0].node_type == "STRUCTURE"
    assert result.nodes[1].node_type == "FUNCTION"


@pytest.mark.parametrize("text", ["", "not JSON", '{"nodes": [], "edges": []}'])
def test_empty_or_malformed_output_is_explicit_failure(text: str) -> None:
    with pytest.raises(AgentOutputError):
        object.__new__(Scout)._parse_graph_response(text)
