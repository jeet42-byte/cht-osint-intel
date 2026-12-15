"""Ingestion and enrichment pipeline orchestrating connectors -> NLP -> SQLite."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from cht_intel.connectors import (
    RawReport,
    fetch_gdelt_reports,
    fetch_rss_reports,
    get_sample_reports,
    load_acled_csv,
)
from cht_intel.db import IntelDatabase, utc_now_iso
from cht_intel.nlp import analyze_report, compute_confidence


@dataclass
class PipelineStats:
    connector: str
    fetched_count: int
    relevant_count: int
    created_events: int
    errors: list[str]


def ingest_reports(
    db: IntelDatabase,
    reports: Iterable[RawReport],
    connector_label: str,
    errors: list[str] | None = None,
) -> PipelineStats:
    """Filter, analyze, deduplicate, and persist a batch of RawReports."""
    started_at = utc_now_iso()
    report_list = list(reports)
    relevant_count = 0
    created_events = 0
    err_list = list(errors or [])

    for rep in report_list:
        extracted = analyze_report(
            title=rep.title,
            summary=rep.summary,
            published_at=rep.published_at,
            force_relevant=rep.force_relevant,
        )
        if not extracted.relevant:
            continue

        relevant_count += 1
        raw_id, _is_new_raw = db.insert_raw_report(
            content_hash=rep.content_hash,
            connector=rep.connector,
            source_name=rep.source_name,
            source_tier=rep.source_tier,
            url=rep.url,
            title=rep.title,
            summary=rep.summary,
            language=rep.language,
            published_at=rep.published_at,
        )

        _event_id, is_created = db.upsert_event(
            cluster_key=extracted.cluster_key,
            title=rep.title,
            summary=rep.summary or rep.title,
            event_type=extracted.event_type,
            tags=extracted.tags,
            actors=extracted.actors,
            district=extracted.location.district if extracted.location else None,
            location_name=extracted.location.name if extracted.location else None,
            lat=extracted.location.lat if extracted.location else None,
            lon=extracted.location.lon if extracted.location else None,
            occurred_at=rep.published_at,
            raw_report_id=raw_id,
            confidence_fn=compute_confidence,
        )
        if is_created:
            created_events += 1

    finished_at = utc_now_iso()
    status = "partial_error" if err_list and report_list else ("error" if err_list else "success")
    db.record_ingestion_run(
        connector=connector_label,
        fetched_count=len(report_list),
        relevant_count=relevant_count,
        created_events=created_events,
        status=status,
        error_message="; ".join(err_list)[:500],
        started_at=started_at,
        finished_at=finished_at,
    )

    return PipelineStats(
        connector=connector_label,
        fetched_count=len(report_list),
        relevant_count=relevant_count,
        created_events=created_events,
        errors=err_list,
    )


def run_live_ingestion(db: IntelDatabase, include_gdelt: bool = True) -> list[PipelineStats]:
    """Run live public RSS and optional GDELT ingestion."""
    results: list[PipelineStats] = []

    rss_reports, rss_errors = fetch_rss_reports()
    results.append(ingest_reports(db, rss_reports, "rss", rss_errors))

    if include_gdelt:
        gdelt_reports, gdelt_errors = fetch_gdelt_reports()
        results.append(ingest_reports(db, gdelt_reports, "gdelt", gdelt_errors))

    return results


def run_sample_seed(db: IntelDatabase) -> PipelineStats:
    """Seed offline sample CHT reports for testing and local demo."""
    return ingest_reports(db, get_sample_reports(), "sample_seed")


def run_acled_import(db: IntelDatabase, csv_path: Path | str) -> PipelineStats:
    """Import an ACLED CSV export into the platform."""
    reports = load_acled_csv(csv_path)
    return ingest_reports(db, reports, "acled")
