"""SQLite storage layer for raw reports, clustered events, provenance, and analyst audit logs."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from cht_intel.config import DEFAULT_DB_PATH


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS raw_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_hash TEXT NOT NULL UNIQUE,
    connector TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_tier TEXT NOT NULL,
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'en',
    published_at TEXT NOT NULL,
    ingested_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cluster_key TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    event_type TEXT NOT NULL,
    tags_json TEXT NOT NULL DEFAULT '[]',
    actors_json TEXT NOT NULL DEFAULT '[]',
    district TEXT,
    location_name TEXT,
    lat REAL,
    lon REAL,
    occurred_at TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 0.5,
    source_count INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'unverified',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS event_sources (
    event_id INTEGER NOT NULL,
    raw_report_id INTEGER NOT NULL,
    linked_at TEXT NOT NULL,
    PRIMARY KEY (event_id, raw_report_id),
    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE,
    FOREIGN KEY (raw_report_id) REFERENCES raw_reports(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS analyst_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL,
    reviewer TEXT NOT NULL,
    previous_status TEXT NOT NULL,
    new_status TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    reviewed_at TEXT NOT NULL,
    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    connector TEXT NOT NULL,
    fetched_count INTEGER NOT NULL DEFAULT 0,
    relevant_count INTEGER NOT NULL DEFAULT 0,
    created_events INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    error_message TEXT NOT NULL DEFAULT '',
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_occurred_at ON events(occurred_at DESC);
CREATE INDEX IF NOT EXISTS idx_events_district ON events(district);
CREATE INDEX IF NOT EXISTS idx_events_status ON events(status);
CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type);
"""


class IntelDatabase:
    """Thread-safe per-call SQLite data access object."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def insert_raw_report(
        self,
        *,
        content_hash: str,
        connector: str,
        source_name: str,
        source_tier: str,
        url: str,
        title: str,
        summary: str,
        language: str,
        published_at: str,
    ) -> tuple[int, bool]:
        """Insert a raw report if new. Returns (report_id, is_new)."""
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT id FROM raw_reports WHERE content_hash = ?",
                (content_hash,),
            ).fetchone()
            if existing:
                return int(existing["id"]), False

            cur = conn.execute(
                """
                INSERT INTO raw_reports (
                    content_hash, connector, source_name, source_tier,
                    url, title, summary, language, published_at, ingested_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    content_hash,
                    connector,
                    source_name,
                    source_tier,
                    url,
                    title,
                    summary,
                    language,
                    published_at,
                    utc_now_iso(),
                ),
            )
            return int(cur.lastrowid), True

    def upsert_event(
        self,
        *,
        cluster_key: str,
        title: str,
        summary: str,
        event_type: str,
        tags: list[str],
        actors: list[str],
        district: str | None,
        location_name: str | None,
        lat: float | None,
        lon: float | None,
        occurred_at: str,
        raw_report_id: int,
        confidence_fn: Any,
    ) -> tuple[int, bool]:
        """Create or merge an event cluster and link the raw report provenance."""
        now = utc_now_iso()
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM events WHERE cluster_key = ?",
                (cluster_key,),
            ).fetchone()

            if row is None:
                cur = conn.execute(
                    """
                    INSERT INTO events (
                        cluster_key, title, summary, event_type, tags_json, actors_json,
                        district, location_name, lat, lon, occurred_at, confidence,
                        source_count, status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'unverified', ?, ?)
                    """,
                    (
                        cluster_key,
                        title,
                        summary,
                        event_type,
                        json.dumps(tags, ensure_ascii=False),
                        json.dumps(actors, ensure_ascii=False),
                        district,
                        location_name,
                        lat,
                        lon,
                        occurred_at,
                        confidence_fn([], 1),
                        now,
                        now,
                    ),
                )
                event_id = int(cur.lastrowid)
                is_created = True
            else:
                event_id = int(row["id"])
                is_created = False
                merged_tags = sorted(set(json.loads(row["tags_json"])) | set(tags))
                merged_actors = sorted(set(json.loads(row["actors_json"])) | set(actors))
                conn.execute(
                    """
                    UPDATE events
                    SET tags_json = ?, actors_json = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        json.dumps(merged_tags, ensure_ascii=False),
                        json.dumps(merged_actors, ensure_ascii=False),
                        now,
                        event_id,
                    ),
                )

            conn.execute(
                """
                INSERT OR IGNORE INTO event_sources (event_id, raw_report_id, linked_at)
                VALUES (?, ?, ?)
                """,
                (event_id, raw_report_id, now),
            )

            sources = conn.execute(
                """
                SELECT DISTINCT r.source_name, r.source_tier
                FROM event_sources es
                JOIN raw_reports r ON r.id = es.raw_report_id
                WHERE es.event_id = ?
                """,
                (event_id,),
            ).fetchall()

            tiers = [s["source_tier"] for s in sources]
            unique_sources = len({s["source_name"] for s in sources})
            new_confidence = confidence_fn(tiers, unique_sources)

            # Auto-promote from 'unverified' to 'corroborated' when >=2 distinct sources agree
            current_status = conn.execute(
                "SELECT status FROM events WHERE id = ?", (event_id,)
            ).fetchone()["status"]
            next_status = (
                "corroborated"
                if current_status == "unverified" and unique_sources >= 2
                else current_status
            )

            conn.execute(
                """
                UPDATE events
                SET confidence = ?, source_count = ?, status = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_confidence, unique_sources, next_status, now, event_id),
            )
            return event_id, is_created

    def list_events(
        self,
        *,
        district: str | None = None,
        event_type: str | None = None,
        status: str | None = None,
        actor: str | None = None,
        query: str | None = None,
        min_confidence: float | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if district:
            clauses.append("district = ?")
            params.append(district)
        if event_type:
            clauses.append("event_type = ?")
            params.append(event_type)
        if status:
            clauses.append("status = ?")
            params.append(status)
        if actor:
            clauses.append("actors_json LIKE ?")
            params.append(f"%{actor}%")
        if query:
            clauses.append("(title LIKE ? OR summary LIKE ? OR location_name LIKE ?)")
            like_q = f"%{query}%"
            params.extend([like_q, like_q, like_q])
        if min_confidence is not None:
            clauses.append("confidence >= ?")
            params.append(min_confidence)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT * FROM events
            {where_sql}
            ORDER BY occurred_at DESC, confidence DESC
            LIMIT ?
        """
        params.append(max(1, min(limit, 500)))

        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._serialize_event(r) for r in rows]

    def get_event_detail(self, event_id: int) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
            if not row:
                return None

            sources = conn.execute(
                """
                SELECT r.id, r.connector, r.source_name, r.source_tier, r.url,
                       r.title, r.summary, r.language, r.published_at
                FROM event_sources es
                JOIN raw_reports r ON r.id = es.raw_report_id
                WHERE es.event_id = ?
                ORDER BY r.published_at DESC
                """,
                (event_id,),
            ).fetchall()

            reviews = conn.execute(
                """
                SELECT id, reviewer, previous_status, new_status, notes, reviewed_at
                FROM analyst_reviews
                WHERE event_id = ?
                ORDER BY reviewed_at DESC
                """,
                (event_id,),
            ).fetchall()

            event = self._serialize_event(row)
            event["sources"] = [dict(s) for s in sources]
            event["reviews"] = [dict(rv) for rv in reviews]
            return event

    def review_event(
        self,
        *,
        event_id: int,
        new_status: str,
        reviewer: str,
        notes: str = "",
    ) -> dict[str, Any] | None:
        valid_statuses = {"unverified", "corroborated", "confirmed", "dismissed"}
        if new_status not in valid_statuses:
            raise ValueError(f"Invalid status '{new_status}'. Expected one of {sorted(valid_statuses)}")

        now = utc_now_iso()
        with self.connect() as conn:
            row = conn.execute("SELECT status FROM events WHERE id = ?", (event_id,)).fetchone()
            if not row:
                return None
            previous_status = row["status"]
            conn.execute(
                "UPDATE events SET status = ?, updated_at = ? WHERE id = ?",
                (new_status, now, event_id),
            )
            conn.execute(
                """
                INSERT INTO analyst_reviews (event_id, reviewer, previous_status, new_status, notes, reviewed_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (event_id, reviewer, previous_status, new_status, notes, now),
            )
        return self.get_event_detail(event_id)

    def record_ingestion_run(
        self,
        *,
        connector: str,
        fetched_count: int,
        relevant_count: int,
        created_events: int,
        status: str,
        error_message: str,
        started_at: str,
        finished_at: str,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO ingestion_runs (
                    connector, fetched_count, relevant_count, created_events,
                    status, error_message, started_at, finished_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    connector,
                    fetched_count,
                    relevant_count,
                    created_events,
                    status,
                    error_message,
                    started_at,
                    finished_at,
                ),
            )

    def get_summary_metrics(self) -> dict[str, Any]:
        with self.connect() as conn:
            total_events = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            total_reports = conn.execute("SELECT COUNT(*) FROM raw_reports").fetchone()[0]
            avg_conf = conn.execute("SELECT COALESCE(AVG(confidence), 0) FROM events").fetchone()[0]

            by_district = [
                {"district": r[0] or "Unspecified", "count": r[1]}
                for r in conn.execute(
                    "SELECT district, COUNT(*) FROM events GROUP BY district ORDER BY COUNT(*) DESC"
                ).fetchall()
            ]
            by_type = [
                {"event_type": r[0], "count": r[1]}
                for r in conn.execute(
                    "SELECT event_type, COUNT(*) FROM events GROUP BY event_type ORDER BY COUNT(*) DESC"
                ).fetchall()
            ]
            by_status = [
                {"status": r[0], "count": r[1]}
                for r in conn.execute(
                    "SELECT status, COUNT(*) FROM events GROUP BY status ORDER BY COUNT(*) DESC"
                ).fetchall()
            ]
            recent_runs = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM ingestion_runs ORDER BY id DESC LIMIT 10"
                ).fetchall()
            ]

            return {
                "total_events": total_events,
                "total_raw_reports": total_reports,
                "average_confidence": round(float(avg_conf), 2),
                "by_district": by_district,
                "by_type": by_type,
                "by_status": by_status,
                "recent_runs": recent_runs,
            }

    @staticmethod
    def _serialize_event(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "cluster_key": row["cluster_key"],
            "title": row["title"],
            "summary": row["summary"],
            "event_type": row["event_type"],
            "tags": json.loads(row["tags_json"]),
            "actors": json.loads(row["actors_json"]),
            "district": row["district"],
            "location_name": row["location_name"],
            "lat": row["lat"],
            "lon": row["lon"],
            "occurred_at": row["occurred_at"],
            "confidence": row["confidence"],
            "source_count": row["source_count"],
            "status": row["status"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
