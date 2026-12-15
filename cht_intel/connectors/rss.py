"""RSS/Atom public news feed connector."""

from __future__ import annotations

import html
import re
from typing import Iterable

import feedparser
import httpx

from cht_intel.config import DEFAULT_RSS_SOURCES, RSSSource
from cht_intel.connectors.base import RawReport, normalize_timestamp

_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub(" ", text or ""))).strip()


def parse_feed_entries(xml_text: str, src: RSSSource) -> list[RawReport]:
    """Parse an RSS/Atom XML payload into normalized RawReport objects."""
    parsed = feedparser.parse(xml_text)
    reports: list[RawReport] = []
    for entry in parsed.entries:
        title = _strip_html(entry.get("title", ""))
        summary = _strip_html(entry.get("summary") or entry.get("description") or "")
        link = (entry.get("link") or src.url).strip()
        published = normalize_timestamp(entry.get("published") or entry.get("updated"))
        if not title:
            continue

        # Aggregator feeds (such as Google News RSS) provide the underlying publisher in entry.source.title
        entry_source = entry.get("source")
        publisher = ""
        if isinstance(entry_source, dict):
            publisher = (entry_source.get("title") or "").strip()
        source_name = publisher or src.name

        reports.append(
            RawReport(
                connector="rss",
                source_name=source_name,
                source_tier=src.reliability_tier,
                url=link,
                title=title,
                summary=summary[:1500],
                language=src.language,
                published_at=published,
            )
        )
    return reports


def fetch_rss_reports(
    sources: Iterable[RSSSource] = DEFAULT_RSS_SOURCES,
    timeout: float = 12.0,
) -> tuple[list[RawReport], list[str]]:
    """Fetch public RSS/Atom feeds and return (reports, errors)."""
    reports: list[RawReport] = []
    errors: list[str] = []

    headers = {"User-Agent": "CHT-OSINT-Intel/0.1 (+public-rss-aggregator)"}
    with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
        for src in sources:
            try:
                resp = client.get(src.url)
                resp.raise_for_status()
                reports.extend(parse_feed_entries(resp.text, src))
            except Exception as exc:
                errors.append(f"{src.name}: {exc}")

    return reports, errors
