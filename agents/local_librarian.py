"""Local SQLite report storage using the same contracts as MongoDB storage."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from bson import ObjectId

from agents.librarian import Librarian
from core.evidence import EvidenceNote
from core.references import ReferenceMetadata
from core.schema import MemoryMetadata, ResearchReport


class LocalLibrarian(Librarian):
    """Persistent single-machine store; connections live only for one operation."""

    def __init__(self, path: str) -> None:
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS reports "
                "(id TEXT PRIMARY KEY, report TEXT NOT NULL, metadata TEXT NOT NULL)"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.path), timeout=5.0)

    def store_report(self, report: ResearchReport) -> ObjectId:
        doc_id = ObjectId()
        metadata = MemoryMetadata(stored_at=datetime.now(timezone.utc), frequency=0)
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO reports (id, report, metadata) VALUES (?, ?, ?)",
                (str(doc_id), report.model_dump_json(), metadata.model_dump_json()),
            )
        return doc_id

    def get_all_reports(self) -> list[tuple[ResearchReport, MemoryMetadata, ObjectId]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, report, metadata FROM reports ORDER BY id DESC"
            ).fetchall()
        return [
            (
                ResearchReport.model_validate_json(report),
                MemoryMetadata.model_validate_json(metadata),
                ObjectId(doc_id),
            )
            for doc_id, report, metadata in rows
        ]

    def delete_report(self, doc_id: ObjectId) -> bool:
        with self._connect() as connection:
            result = connection.execute("DELETE FROM reports WHERE id = ?", (str(doc_id),))
        return result.rowcount > 0

    def save_references(
        self,
        doc_id: ObjectId,
        previous: list[ReferenceMetadata],
        updated: list[ReferenceMetadata],
    ) -> bool:
        with self._connect() as connection:
            # Lock before reading so concurrent writers cannot lose references.
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT report FROM reports WHERE id = ?", (str(doc_id),)
            ).fetchone()
            if row is None:
                return False
            report = ResearchReport.model_validate_json(row[0])
            if report.references != previous:
                return False
            raw = json.loads(row[0])
            raw["references"] = [reference.model_dump(mode="json") for reference in updated]
            try:
                ResearchReport.model_validate(raw)
            except ValueError:
                return False
            connection.execute(
                "UPDATE reports SET report = ? WHERE id = ?",
                (json.dumps(raw, ensure_ascii=False), str(doc_id)),
            )
        return True

    def save_evidence_notes(
        self,
        doc_id: ObjectId,
        previous: list[EvidenceNote],
        updated: list[EvidenceNote],
    ) -> bool:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT report FROM reports WHERE id = ?", (str(doc_id),)
            ).fetchone()
            if row is None:
                return False
            report = ResearchReport.model_validate_json(row[0])
            if report.evidence_notes != previous:
                return False
            raw = json.loads(row[0])
            raw["evidence_notes"] = [note.model_dump(mode="json") for note in updated]
            try:
                ResearchReport.model_validate(raw)
            except ValueError:
                return False
            connection.execute(
                "UPDATE reports SET report = ? WHERE id = ?",
                (json.dumps(raw, ensure_ascii=False), str(doc_id)),
            )
        return True
