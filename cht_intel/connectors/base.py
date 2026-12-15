"""Connector interfaces and normalized RawReport payload."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


def normalize_timestamp(raw_ts: str | None) -> str:
    """Parse RFC-2822 / ISO / GDELT timestamps into UTC ISO-8601 strings."""
    if not raw_ts:
        return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    cleaned = raw_ts.strip()
    # GDELT compact format e.g. 20261215T123000Z or 20261215123000
    for fmt in ("%Y%m%dT%H%M%SZ", "%Y%m%d%H%M%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(cleaned, fmt).replace(tzinfo=timezone.utc)
            return dt.isoformat()
        except ValueError:
            pass

    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()
    except ValueError:
        pass

    try:
        dt = parsedate_to_datetime(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()
    except (TypeError, ValueError):
        return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(frozen=True)
class RawReport:
    connector: str
    source_name: str
    source_tier: str
    url: str
    title: str
    summary: str
    language: str
    published_at: str
    force_relevant: bool = False

    @property
    def content_hash(self) -> str:
        raw = f"{self.source_name}|{self.url.strip()}|{self.title.strip()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()
