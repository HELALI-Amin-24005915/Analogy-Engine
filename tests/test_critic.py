"""Scientific verdicts must fail closed on malformed model output."""

import json

import pytest

from agents.critic import Critic
from core.schema import AnalogyMapping, NodeMatch


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"is_consistent": "false", "issues": [], "confidence": 0.9},
        {"is_consistent": True, "issues": [], "confidence": 1.1},
        {"is_consistent": True, "issues": [], "confidence": float("nan")},
        {"is_consistent": True, "issues": "none", "confidence": 0.9},
    ],
)
def test_malformed_verdict_is_not_accepted(payload: dict[str, object]) -> None:
    critic = object.__new__(Critic)
    mapping = AnalogyMapping(graph_a_id="a", graph_b_id="b")
    result = critic._parse_response(json.dumps(payload), mapping)
    assert result.is_consistent is False
    assert result.confidence == 0.0


def test_valid_verdict_cannot_accept_empty_mapping() -> None:
    critic = object.__new__(Critic)
    result = critic._parse_response(
        '{"is_consistent": true, "issues": [], "confidence": 0.9}',
        AnalogyMapping(graph_a_id="a", graph_b_id="b"),
    )
    assert not result.is_consistent


def test_explicit_rejection_is_preserved() -> None:
    critic = object.__new__(Critic)
    result = critic._parse_response(
        '{"is_consistent": false, "issues": ["Different mechanisms"], "confidence": 0.9}',
        AnalogyMapping(
            graph_a_id="a",
            graph_b_id="b",
            node_matches=[NodeMatch(source_id="x", target_id="y", reasoning="candidate")],
        ),
    )
    assert not result.is_consistent
    assert result.issues == ["Different mechanisms"]
