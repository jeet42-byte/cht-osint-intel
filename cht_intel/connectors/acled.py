"""ACLED CSV conflict-event dataset importer."""

from __future__ import annotations

import csv
from pathlib import Path

from cht_intel.connectors.base import RawReport, normalize_timestamp


def load_acled_csv(csv_path: Path | str) -> list[RawReport]:
    """Parse an ACLED CSV export into normalized RawReport items."""
    path = Path(csv_path)
    reports: list[RawReport] = []

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for idx, row in enumerate(reader, start=1):
            event_id = (row.get("event_id_cnty") or row.get("data_id") or f"row-{idx}").strip()
            event_date = normalize_timestamp(row.get("event_date"))
            sub_type = (row.get("sub_event_type") or row.get("event_type") or "Incident").strip()
            location = (row.get("location") or row.get("admin2") or row.get("admin1") or "").strip()
            notes = (row.get("notes") or "").strip()
            source = (row.get("source") or "ACLED").strip()

            title = f"{sub_type} in {location}".strip() if location else sub_type
            summary = f"{location}: {notes}" if location and notes else (notes or title)

            reports.append(
                RawReport(
                    connector="acled",
                    source_name=f"ACLED ({source})",
                    source_tier="acled",
                    url=f"https://acleddata.com/event/{event_id}",
                    title=title,
                    summary=summary[:1500],
                    language="en",
                    published_at=event_date,
                    force_relevant=True,
                )
            )

    return reports
