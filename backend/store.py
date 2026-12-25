"""Finished debates, kept in one SQLite file."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path


class Store:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._open()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS debates ("
                "id TEXT PRIMARY KEY, created_at REAL, summary TEXT NOT NULL, events TEXT NOT NULL)"
            )

    def _open(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def save(self, summary: dict, events: list[dict]) -> None:
        with closing(self._open()) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO debates VALUES (?, ?, ?, ?)",
                (summary["id"], summary["created_at"], json.dumps(summary), json.dumps(events)),
            )

    def list(self, limit: int = 200) -> list[dict]:
        with closing(self._open()) as db:
            rows = db.execute("SELECT summary FROM debates ORDER BY created_at DESC LIMIT ?", (limit,))
            return [json.loads(r[0]) for r in rows]

    def get(self, debate_id: str) -> dict | None:
        with closing(self._open()) as db:
            row = db.execute("SELECT summary, events FROM debates WHERE id = ?", (debate_id,)).fetchone()
        return {**json.loads(row[0]), "events": json.loads(row[1])} if row else None

    def vote(self, debate_id: str, when: str, side: str) -> dict | None:
        saved = self.get(debate_id)
        if not saved:
            return None
        events = saved.pop("events")
        saved["votes"][when] = side
        self.save(saved, events)
        return saved["votes"]

    def delete(self, debate_id: str) -> bool:
        with closing(self._open()) as db, db:
            return db.execute("DELETE FROM debates WHERE id = ?", (debate_id,)).rowcount > 0
