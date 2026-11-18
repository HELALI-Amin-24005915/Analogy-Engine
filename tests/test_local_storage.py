"""Exercise the real SQLite store across connections, without external services."""

from datetime import datetime, timezone
from pathlib import Path

from agents.local_librarian import LocalLibrarian
from core.references import ReferenceMetadata
from data_manager import get_existing_data


def test_reports_survive_reopening_and_can_be_deleted(tmp_path: Path) -> None:
    path = str(tmp_path / "research.sqlite3")
    first = LocalLibrarian(path)
    report = get_existing_data()[0]
    doc_id = first.store_report(report)
    reopened = LocalLibrarian(path)
    saved, _, stored_id = reopened.get_all_reports()[0]
    assert saved == report
    assert stored_id == doc_id
    assert reopened.search_analogies(report.summary.split()[0])
    assert reopened.delete_report(doc_id)
    assert not reopened.delete_report(doc_id)
    assert reopened.get_all_reports() == []


def test_reference_update_is_persistent_and_rejects_stale_writer(tmp_path: Path) -> None:
    path = str(tmp_path / "research.sqlite3")
    first, second = LocalLibrarian(path), LocalLibrarian(path)
    doc_id = first.store_report(get_existing_data()[0])
    reference = ReferenceMetadata(
        doi="10.1234/test",
        title="Test paper",
        authors=[],
        retrieved_at=datetime.now(timezone.utc),
    )
    assert first.save_references(doc_id, [], [reference])
    assert not second.save_references(doc_id, [], [])
    report, _, _ = second.get_all_reports()[0]
    assert report.references == [reference]
    assert second.delete_report(doc_id)
    assert not first.save_references(doc_id, [reference], [])
