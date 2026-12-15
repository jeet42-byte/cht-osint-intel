"""FastAPI endpoint and export tests."""

from pathlib import Path

from fastapi.testclient import TestClient

from cht_intel.api import create_app
from cht_intel.db import IntelDatabase
from cht_intel.exports import export_static_bundle
from cht_intel.pipeline import run_sample_seed


def test_api_end_to_end(tmp_path: Path) -> None:
    app = create_app(tmp_path / "api_test.db")
    client = TestClient(app)

    assert client.get("/api/health").status_code == 200
    assert client.get("/").status_code == 200

    seed_res = client.post("/api/ingest/seed")
    assert seed_res.status_code == 200
    assert seed_res.json()["relevant_count"] == 7

    # Manual intake
    manual_res = client.post(
        "/api/ingest/manual",
        json={
            "source_name": "Local Bulletin",
            "source_tier": "regional_media",
            "url": "https://example.org/manual/lama-alert",
            "title": "Roadblock reported near Lama bridge",
            "summary": "Temporary roadblock halted vehicles in Lama upazila of Bandarban.",
            "language": "en",
        },
    )
    assert manual_res.status_code == 200
    assert manual_res.json()["created_events"] == 1

    # Filter by district
    bandarban = client.get("/api/events?district=Bandarban")
    assert bandarban.status_code == 200
    assert bandarban.json()["count"] >= 3

    # Detail + review
    event_id = bandarban.json()["events"][0]["id"]
    detail = client.get(f"/api/events/{event_id}")
    assert detail.status_code == 200
    assert len(detail.json()["sources"]) >= 1

    review = client.post(
        f"/api/events/{event_id}/review",
        json={"status": "confirmed", "reviewer": "Lead Analyst", "notes": "Verified"},
    )
    assert review.status_code == 200
    assert review.json()["status"] == "confirmed"

    # Exports
    geojson = client.get("/api/export/geojson")
    assert geojson.status_code == 200
    assert geojson.json()["type"] == "FeatureCollection"
    assert len(geojson.json()["features"]) >= 1

    csv_resp = client.get("/api/export/csv")
    assert csv_resp.status_code == 200
    assert "occurred_at,district,location_name" in csv_resp.text

    sitrep = client.get("/api/export/sitrep")
    assert sitrep.status_code == 200
    assert "# CHT Regional Situational Report (SITREP)" in sitrep.text


def test_export_static_bundle(tmp_path: Path) -> None:
    db = IntelDatabase(tmp_path / "static_test.db")
    run_sample_seed(db)

    out_dir = tmp_path / "docs"
    res = export_static_bundle(db, out_dir)
    assert res["events_exported"] == 6
    for rel in (
        "index.html",
        "app.js",
        "styles.css",
        ".nojekyll",
        "data/summary.json",
        "data/events.json",
        "data/events.geojson",
        "data/cht_events.csv",
        "data/SITREP.md",
    ):
        assert (out_dir / rel).exists(), f"Missing static output {rel}"
