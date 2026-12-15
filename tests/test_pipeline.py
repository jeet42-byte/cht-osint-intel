"""Integration tests for database clustering, corroboration, deduplication, and ACLED import."""

from pathlib import Path

from cht_intel.config import RSSSource
from cht_intel.connectors.rss import parse_feed_entries
from cht_intel.db import IntelDatabase
from cht_intel.pipeline import run_acled_import, run_sample_seed


def test_seed_clusters_and_corroborates(tmp_path: Path) -> None:
    db = IntelDatabase(tmp_path / "test.db")
    stats = run_sample_seed(db)

    assert stats.fetched_count == 7
    assert stats.relevant_count == 7
    assert stats.created_events == 6

    events = db.list_events()
    assert len(events) == stats.created_events

    corroborated = [e for e in events if e["status"] == "corroborated"]
    assert len(corroborated) == 1
    assert corroborated[0]["source_count"] == 2
    assert corroborated[0]["location_name"] == "Ruma"

    # Re-running seed should deduplicate without creating new events
    stats_repeat = run_sample_seed(db)
    assert stats_repeat.created_events == 0
    assert db.get_summary_metrics()["total_raw_reports"] == 7


def test_analyst_review_creates_audit_trail(tmp_path: Path) -> None:
    db = IntelDatabase(tmp_path / "review.db")
    run_sample_seed(db)
    first_id = db.list_events()[0]["id"]

    updated = db.review_event(
        event_id=first_id,
        new_status="confirmed",
        reviewer="Senior Analyst",
        notes="Confirmed via official bulletin and two independent dailies.",
    )
    assert updated is not None
    assert updated["status"] == "confirmed"
    assert len(updated["reviews"]) == 1
    assert updated["reviews"][0]["reviewer"] == "Senior Analyst"


def test_acled_csv_import(tmp_path: Path) -> None:
    csv_file = tmp_path / "acled_sample.csv"
    csv_file.write_text(
        "event_id_cnty,event_date,event_type,sub_event_type,admin1,admin2,location,source,notes\n"
        "BGD1001,2026-12-01,Battles,Armed clash,Chattogram,Bandarban,Thanchi,Daily Star,Clashes reported near Thanchi.\n",
        encoding="utf-8",
    )

    db = IntelDatabase(tmp_path / "acled.db")
    stats = run_acled_import(db, csv_file)
    assert stats.relevant_count == 1
    assert stats.created_events == 1

    ev = db.list_events()[0]
    assert ev["district"] == "Bandarban"
    assert ev["location_name"] == "Thanchi"
    assert ev["confidence"] >= 0.9


def test_rss_parser_preserves_underlying_publisher() -> None:
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>Google News CHT</title>
        <item>
          <title>Joint forces patrol in Ruma - The Daily Star</title>
          <link>https://example.org/ruma</link>
          <pubDate>Tue, 15 Dec 2026 10:00:00 GMT</pubDate>
          <description>&lt;p&gt;Security patrol in Ruma.&lt;/p&gt;</description>
          <source url="https://www.thedailystar.net">The Daily Star</source>
        </item>
      </channel>
    </rss>"""
    src = RSSSource(
        name="Google News CHT (EN)",
        url="https://news.google.com/rss",
        reliability_tier="regional_media",
        language="en",
    )
    reports = parse_feed_entries(xml, src)
    assert len(reports) == 1
    assert reports[0].source_name == "The Daily Star"
    assert reports[0].summary == "Security patrol in Ruma."
