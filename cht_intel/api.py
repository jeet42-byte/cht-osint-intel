"""FastAPI REST API and static analyst workbench for CHT OSINT Intel."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from cht_intel import __version__
from cht_intel.config import DEFAULT_DB_PATH, PUBLIC_ACTORS
from cht_intel.connectors.base import RawReport, normalize_timestamp
from cht_intel.db import IntelDatabase
from cht_intel.pipeline import ingest_reports, run_live_ingestion, run_sample_seed

STATIC_DIR = Path(__file__).resolve().parent / "static"


class ReviewRequest(BaseModel):
    status: str = Field(..., pattern="^(unverified|corroborated|confirmed|dismissed)$")
    reviewer: str = Field(..., min_length=1, max_length=80)
    notes: str = Field(default="", max_length=1000)


class ManualIntakeRequest(BaseModel):
    source_name: str = Field(..., min_length=1, max_length=120)
    source_tier: str = Field(
        default="analyst_manual",
        pattern="^(official|established_media|regional_media|analyst_manual|social_public)$",
    )
    url: str = Field(..., min_length=1, max_length=500)
    title: str = Field(..., min_length=3, max_length=300)
    summary: str = Field(default="", max_length=3000)
    language: str = Field(default="en", pattern="^(en|bn)$")
    published_at: Optional[str] = None
    force_relevant: bool = True


def create_app(db_path: Path | str | None = None) -> FastAPI:
    database = IntelDatabase(db_path or DEFAULT_DB_PATH)

    application = FastAPI(
        title="CHT OSINT Intel API",
        description="Event-centric regional situational awareness and corroboration workbench.",
        version=__version__,
    )
    application.state.db = database

    @application.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @application.get("/api/meta")
    def metadata() -> dict[str, Any]:
        return {
            "districts": ["Bandarban", "Rangamati", "Khagrachhari"],
            "event_types": [
                "armed_clash",
                "abduction_extortion",
                "security_operation",
                "disruption_blockade",
                "displacement_humanitarian",
                "official_advisory",
                "other_security_report",
            ],
            "statuses": ["unverified", "corroborated", "confirmed", "dismissed"],
            "actors": list(PUBLIC_ACTORS),
        }

    @application.get("/api/events")
    def list_events(
        district: Optional[str] = None,
        event_type: Optional[str] = None,
        status: Optional[str] = None,
        actor: Optional[str] = None,
        q: Optional[str] = None,
        min_confidence: Optional[float] = Query(default=None, ge=0.0, le=1.0),
        limit: int = Query(default=100, ge=1, le=500),
    ) -> dict[str, Any]:
        items = database.list_events(
            district=district or None,
            event_type=event_type or None,
            status=status or None,
            actor=actor or None,
            query=q or None,
            min_confidence=min_confidence,
            limit=limit,
        )
        return {"count": len(items), "events": items}

    @application.get("/api/events/{event_id}")
    def get_event(event_id: int) -> dict[str, Any]:
        detail = database.get_event_detail(event_id)
        if not detail:
            raise HTTPException(status_code=404, detail="Event not found")
        return detail

    @application.post("/api/events/{event_id}/review")
    def review_event(event_id: int, payload: ReviewRequest) -> dict[str, Any]:
        updated = database.review_event(
            event_id=event_id,
            new_status=payload.status,
            reviewer=payload.reviewer.strip(),
            notes=payload.notes.strip(),
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Event not found")
        return updated

    @application.get("/api/analytics/summary")
    def analytics_summary() -> dict[str, Any]:
        return database.get_summary_metrics()

    @application.post("/api/ingest/seed")
    def ingest_seed() -> dict[str, Any]:
        stats = run_sample_seed(database)
        return stats.__dict__

    @application.post("/api/ingest/live")
    def ingest_live(include_gdelt: bool = True) -> dict[str, Any]:
        results = run_live_ingestion(database, include_gdelt=include_gdelt)
        return {"runs": [r.__dict__ for r in results]}

    @application.post("/api/ingest/manual")
    def ingest_manual(payload: ManualIntakeRequest) -> dict[str, Any]:
        report = RawReport(
            connector="manual_intake",
            source_name=payload.source_name.strip(),
            source_tier=payload.source_tier,
            url=payload.url.strip(),
            title=payload.title.strip(),
            summary=payload.summary.strip() or payload.title.strip(),
            language=payload.language,
            published_at=normalize_timestamp(payload.published_at),
            force_relevant=payload.force_relevant,
        )
        stats = ingest_reports(database, [report], "manual_intake")
        return stats.__dict__

    @application.get("/api/export/geojson")
    def export_geojson(
        district: Optional[str] = None,
        status: Optional[str] = None,
    ) -> dict[str, Any]:
        events = database.list_events(district=district or None, status=status or None, limit=500)
        features = []
        for ev in events:
            if ev["lat"] is None or ev["lon"] is None:
                continue
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [ev["lon"], ev["lat"]]},
                    "properties": {
                        "id": ev["id"],
                        "title": ev["title"],
                        "event_type": ev["event_type"],
                        "district": ev["district"],
                        "location_name": ev["location_name"],
                        "occurred_at": ev["occurred_at"],
                        "confidence": ev["confidence"],
                        "source_count": ev["source_count"],
                        "status": ev["status"],
                        "actors": ev["actors"],
                    },
                }
            )
        return {"type": "FeatureCollection", "features": features}

    @application.get("/api/export/csv")
    def export_csv(
        district: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Response:
        events = database.list_events(district=district or None, status=status or None, limit=500)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "id",
                "occurred_at",
                "district",
                "location_name",
                "lat",
                "lon",
                "event_type",
                "status",
                "confidence",
                "source_count",
                "actors",
                "title",
            ]
        )
        for ev in events:
            writer.writerow(
                [
                    ev["id"],
                    ev["occurred_at"],
                    ev["district"] or "",
                    ev["location_name"] or "",
                    ev["lat"] if ev["lat"] is not None else "",
                    ev["lon"] if ev["lon"] is not None else "",
                    ev["event_type"],
                    ev["status"],
                    ev["confidence"],
                    ev["source_count"],
                    "; ".join(ev["actors"]),
                    ev["title"],
                ]
            )
        return Response(
            content=buf.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=cht_events.csv"},
        )

    @application.get("/api/export/sitrep", response_class=PlainTextResponse)
    def export_sitrep() -> str:
        summary = database.get_summary_metrics()
        events = database.list_events(limit=50)
        active = [e for e in events if e["status"] != "dismissed"]

        lines = [
            "# CHT Regional Situational Report (SITREP)",
            "",
            f"- **Total Clustered Events:** {summary['total_events']}",
            f"- **Total Raw Public Reports:** {summary['total_raw_reports']}",
            f"- **Average Confidence Score:** {summary['average_confidence']}",
            "",
            "## Events by District",
        ]
        for row in summary["by_district"]:
            lines.append(f"- **{row['district']}:** {row['count']}")

        lines.extend(["", "## Recent Incidents (Excludes Dismissed)"])
        if not active:
            lines.append("- No active events recorded.")
        for ev in active[:25]:
            loc = ev["location_name"] or ev["district"] or "CHT"
            actors = ", ".join(ev["actors"]) if ev["actors"] else "Unspecified"
            lines.append(
                f"- **[{ev['status'].upper()} | {ev['confidence']:.2f} | {ev['source_count']} src]** "
                f"{ev['occurred_at'][:10]} — *{loc}* ({ev['event_type']}): {ev['title']} "
                f"[Referenced orgs: {actors}]"
            )
        return "\n".join(lines) + "\n"

    if STATIC_DIR.exists():
        application.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")

    return application


app = create_app()
