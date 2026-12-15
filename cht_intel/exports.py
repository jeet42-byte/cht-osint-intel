"""Shared export formatters (GeoJSON, CSV, SITREP) and static bundle builder."""

from __future__ import annotations

import csv
import io
import json
import shutil
from pathlib import Path
from typing import Any

from cht_intel.db import IntelDatabase, utc_now_iso

STATIC_DIR = Path(__file__).resolve().parent / "static"


def build_geojson(events: list[dict[str, Any]]) -> dict[str, Any]:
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


def build_csv(events: list[dict[str, Any]]) -> str:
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
    return buf.getvalue()


def build_sitrep(summary: dict[str, Any], events: list[dict[str, Any]]) -> str:
    active = [e for e in events if e["status"] != "dismissed"]

    lines = [
        "# CHT Regional Situational Report (SITREP)",
        "",
        f"- **Generated At (UTC):** {utc_now_iso()}",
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


def export_static_bundle(db: IntelDatabase, out_dir: Path | str) -> dict[str, int]:
    """Export frontend assets plus static JSON/GeoJSON/CSV/SITREP snapshot for GitHub Pages."""
    target = Path(out_dir)
    data_dir = target / "data"
    target.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    for asset in ("index.html", "styles.css", "app.js"):
        src = STATIC_DIR / asset
        if src.exists():
            shutil.copy2(src, target / asset)

    # Disable Jekyll processing on GitHub Pages
    (target / ".nojekyll").write_text("", encoding="utf-8")

    summary = db.get_summary_metrics()
    summary["generated_at"] = utc_now_iso()
    events = db.list_events(limit=500)

    detailed_events: list[dict[str, Any]] = []
    for ev in events:
        detail = db.get_event_detail(ev["id"])
        detailed_events.append(detail or ev)

    (data_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (data_dir / "events.json").write_text(
        json.dumps({"count": len(detailed_events), "events": detailed_events}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (data_dir / "events.geojson").write_text(
        json.dumps(build_geojson(events), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (data_dir / "cht_events.csv").write_text(build_csv(events), encoding="utf-8")
    (data_dir / "SITREP.md").write_text(build_sitrep(summary, events), encoding="utf-8")

    return {"events_exported": len(detailed_events)}
