"""Evidence notes retain contradiction and never claim automatic verification."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from agents.local_librarian import LocalLibrarian
from core.evidence import EvidenceNote
from core.references import ReferenceMetadata
from core.schema import ResearchReport
from data_manager import get_existing_data


def reference() -> ReferenceMetadata:
    return ReferenceMetadata(
        doi="10.1234/test", title="Test", authors=[], retrieved_at=datetime.now(timezone.utc)
    )


def note(claim: str) -> EvidenceNote:
    return EvidenceNote(
        claim=claim,
        doi="10.1234/test",
        source_passage="The response did not improve.",
        excerpt="did not improve",
        locator="Results, paragraph 2",
        assessment="contradicts",
        reviewed_at=datetime.now(timezone.utc),
    )


def test_excerpt_must_occur_in_supplied_context() -> None:
    data = note("Claim").model_dump()
    data["excerpt"] = "An invented improvement"
    with pytest.raises(ValidationError, match="exact excerpt"):
        EvidenceNote.model_validate(data)


def test_review_must_link_existing_claim_and_reference() -> None:
    report = get_existing_data()[0]
    data = report.model_dump()
    data["evidence_notes"] = [note(report.findings[0]).model_dump()]
    with pytest.raises(ValidationError, match="attached DOI"):
        ResearchReport.model_validate(data)
    data["references"] = [reference().model_dump()]
    validated = ResearchReport.model_validate(data)
    assert validated.evidence_notes[0].assessment == "contradicts"
    assert validated.references[0].claim_support == "not_assessed"
    data["evidence_notes"][0]["claim"] = "Different report finding"
    with pytest.raises(ValidationError):
        ResearchReport.model_validate(data)


def test_sqlite_reviews_survive_reopening_and_reject_stale_updates(tmp_path: Path) -> None:
    path = str(tmp_path / "review.sqlite3")
    store = LocalLibrarian(path)
    report = get_existing_data()[0]
    report.references = [reference()]
    doc_id = store.store_report(report)
    review = note(report.findings[0])
    assert store.save_evidence_notes(doc_id, [], [review])
    reopened = LocalLibrarian(path)
    assert reopened.get_all_reports()[0][0].evidence_notes == [review]
    assert not reopened.save_references(doc_id, report.references, [])
    assert not reopened.save_evidence_notes(doc_id, [], [])
    assert reopened.save_evidence_notes(doc_id, [review], [])


def test_sqlite_does_not_save_review_for_unattached_reference(tmp_path: Path) -> None:
    store = LocalLibrarian(str(tmp_path / "review.sqlite3"))
    report = get_existing_data()[0]
    doc_id = store.store_report(report)
    assert not store.save_evidence_notes(doc_id, [], [note(report.findings[0])])


def test_research_record_keeps_review_provenance_and_context() -> None:
    import json

    from core.reproducibility import build_research_record, verify_research_record

    report = get_existing_data()[0]
    report.references = [reference()]
    report.evidence_notes = [note(report.findings[0])]
    report.properties.update(graph_a={"nodes": [], "edges": []}, graph_b={"nodes": [], "edges": []})
    exported = build_research_record(report)
    verify_research_record(exported)
    payload = json.loads(exported)["record"]["report"]
    assert payload["evidence_notes"][0]["assessment"] == "contradicts"
    assert payload["evidence_notes"][0]["source_passage"] == "The response did not improve."
    assert payload["references"][0]["claim_support"] == "not_assessed"
