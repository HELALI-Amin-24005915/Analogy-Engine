"""Exported research can be checked offline without exporting configuration."""

import json

import pytest

from core.reproducibility import build_research_record, capture_provenance, verify_research_record
from core.schema import ResearchReport
from data_manager import get_existing_data


def traced_report() -> ResearchReport:
    report = get_existing_data()[0]
    report.properties["graph_a"] = {"nodes": [], "edges": []}
    report.properties["graph_b"] = {"nodes": [], "edges": []}
    return report


def test_round_trip_recomputes_checks() -> None:
    text = build_research_record(traced_report())
    result = verify_research_record(text)
    assert result["valid"] is False  # demo mapping has no corresponding graph nodes
    assert result["preservation"] is None


def test_arbitrary_properties_and_connection_secrets_are_excluded() -> None:
    report = traced_report()
    report.properties["api_key"] = "secret-marker"
    report.hypothesis.properties["raw_response"] = "secret-marker"
    report.hypothesis.mapping.properties["api_key"] = "secret-marker"
    report.properties["provenance"] = capture_provenance(
        {
            "config_list": [
                {
                    "model": "test-model",
                    "api_key": "secret-marker",
                    "base_url": "secret-marker",
                }
            ]
        },
        {"scout": "Extract graph"},
    )
    text = build_research_record(report)
    assert "secret-marker" not in text
    assert "test-model" in text


def test_tampering_is_detected() -> None:
    envelope = json.loads(build_research_record(traced_report()))
    envelope["record"]["report"]["summary"] = "Changed"
    with pytest.raises(ValueError, match="digest mismatch"):
        verify_research_record(json.dumps(envelope))


def test_missing_graph_is_not_invented() -> None:
    report = traced_report()
    del report.properties["graph_a"]
    with pytest.raises(ValueError):
        build_research_record(report)
