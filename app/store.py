from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

from .schemas import FrameObservation, FrameRecord


SCHEMA = """
CREATE TABLE IF NOT EXISTS frames (
    timestamp_s REAL NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    scene TEXT NOT NULL DEFAULT '',
    visible_text TEXT NOT NULL DEFAULT '[]',
    products TEXT NOT NULL DEFAULT '[]',
    price TEXT,
    promotions TEXT NOT NULL DEFAULT '[]',
    risks TEXT NOT NULL DEFAULT '[]',
    summary TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (timestamp_s, source)
)
"""


class FrameStore:
    """Small SQLite store; one frame observation per (timestamp, source)."""

    def __init__(self, path: str = ":memory:") -> None:
        self.path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute(SCHEMA)
            self._conn.commit()

    def add(self, observation: FrameObservation, source: str = "") -> FrameRecord:
        record = FrameRecord(**observation.model_dump(), source=source)
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO frames (
                    timestamp_s, source, scene, visible_text, products,
                    price, promotions, risks, summary
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(timestamp_s, source) DO UPDATE SET
                    scene=excluded.scene,
                    visible_text=excluded.visible_text,
                    products=excluded.products,
                    price=excluded.price,
                    promotions=excluded.promotions,
                    risks=excluded.risks,
                    summary=excluded.summary
                """,
                (
                    record.timestamp_s,
                    record.source,
                    record.scene,
                    json.dumps(record.visible_text, ensure_ascii=False),
                    json.dumps(record.products, ensure_ascii=False),
                    record.price,
                    json.dumps(record.promotions, ensure_ascii=False),
                    json.dumps(record.risks, ensure_ascii=False),
                    record.summary,
                ),
            )
            self._conn.commit()
        return record

    def timeline(self, window_s: float | None = None) -> list[FrameRecord]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM frames ORDER BY timestamp_s ASC, source ASC"
            ).fetchall()
        records = [self._row_to_record(row) for row in rows]
        if window_s is not None and records:
            latest = max(r.timestamp_s for r in records)
            floor = latest - window_s
            records = [r for r in records if r.timestamp_s >= floor]
        return records

    def clear(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM frames")
            self._conn.commit()

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> FrameRecord:
        return FrameRecord(
            timestamp_s=row["timestamp_s"],
            source=row["source"],
            scene=row["scene"],
            visible_text=json.loads(row["visible_text"]),
            products=json.loads(row["products"]),
            price=row["price"],
            promotions=json.loads(row["promotions"]),
            risks=json.loads(row["risks"]),
            summary=row["summary"],
        )