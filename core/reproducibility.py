"""Portable research records with explicit fields and offline structural verification."""

import hashlib
import json
from importlib.metadata import PackageNotFoundError, version
from typing import Any

from core.schema import LogicalPropertyGraph, ResearchReport
from core.structure import assess_structure

SCHEMA_VERSION = "analogy-engine.research-record.v1"


def capture_provenance(llm_config: dict[str, Any], prompts: dict[str, str]) -> dict[str, Any]:
    """Record model identity and exact prompts, never keys, endpoints or config blobs."""
    entry = llm_config["config_list"][0]
    packages: dict[str, str] = {}
    for package in ("autogen", "openai", "pydantic"):
        try:
            packages[package] = version(package)
        except PackageNotFoundError:
            packages[package] = "unknown"
    return {
        "model": entry["model"],
        "protocol": entry.get("api_type", "openai"),
        "packages": packages,
        "system_prompts": prompts,
        "limitations": (
            "Provider defaults and nondeterministic generation may prevent identical replay."
        ),
    }


def _graph_record(raw: Any) -> dict[str, Any]:
    graph = LogicalPropertyGraph.model_validate(raw)
    # Free-form properties are not needed for these checks and may contain configuration.
    return graph.model_dump(
        exclude={"nodes": {"__all__": {"properties"}}, "edges": {"__all__": {"properties"}}}
    )


def build_research_record(report: ResearchReport) -> str:
    """Export an allowlisted record; refuse missing graph traces rather than invent them.

    Research text is included and should be reviewed before sharing. Arbitrary
    report/mapping/graph properties and raw provider responses are excluded.
    A SHA-256 digest detects accidental changes; it is not a digital signature.
    """
    graph_a = _graph_record(report.properties.get("graph_a"))
    graph_b = _graph_record(report.properties.get("graph_b"))
    clean_report = report.model_dump(
        mode="json",
        exclude={
            "properties": True,
            "hypothesis": {"properties": True, "mapping": {"properties": True}},
        },
    )
    provenance = report.properties.get("provenance")
    # Only internally defined provenance fields are allowed through.
    clean_provenance = {
        field: provenance[field]
        for field in ("model", "protocol", "packages", "system_prompts", "limitations")
        if isinstance(provenance, dict) and field in provenance
    }
    payload = {
        "schema_version": SCHEMA_VERSION,
        "report": clean_report,
        "graphs": {"source": graph_a, "target": graph_b},
        "provenance": clean_provenance,
        "structure_assessment": assess_structure(
            report.hypothesis.mapping,
            LogicalPropertyGraph.model_validate(graph_a),
            LogicalPropertyGraph.model_validate(graph_b),
        ).model_dump(),
        "limitations": [
            "Research content may be confidential; review before sharing.",
            "Source URLs are search leads, not verified support for claims.",
            "Structural consistency is not experimental validation or evidence of novelty.",
            "Unknown historical model or prompt settings are not reconstructed.",
        ],
    }
    canonical = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    envelope = {"sha256": hashlib.sha256(canonical.encode()).hexdigest(), "record": payload}
    return json.dumps(envelope, ensure_ascii=False, indent=2, allow_nan=False)


def verify_research_record(text: str) -> dict[str, Any]:
    """Verify the digest and independently recompute the structural assessment."""
    envelope = json.loads(text)
    payload = envelope["record"]
    canonical = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    if hashlib.sha256(canonical.encode()).hexdigest() != envelope["sha256"]:
        raise ValueError("Record digest mismatch.")
    if payload["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported research record version.")
    report = ResearchReport.model_validate(payload["report"])
    assessment = assess_structure(
        report.hypothesis.mapping,
        LogicalPropertyGraph.model_validate(payload["graphs"]["source"]),
        LogicalPropertyGraph.model_validate(payload["graphs"]["target"]),
    ).model_dump()
    if assessment != payload["structure_assessment"]:
        raise ValueError("Stored assessment does not match the recomputed graph checks.")
    return assessment
