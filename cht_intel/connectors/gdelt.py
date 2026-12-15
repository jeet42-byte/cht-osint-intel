"""GDELT Doc 2.0 public news API connector."""

from __future__ import annotations

import time

import httpx

from cht_intel.connectors.base import RawReport, normalize_timestamp

GDELT_DOC_ENDPOINT = "https://api.gdeltproject.org/api/v2/doc/doc"
DEFAULT_GDELT_QUERY = (
    '("Chittagong Hill Tracts" OR "Bandarban" OR "Rangamati" OR "Khagrachhari" '
    'OR "Ruma" OR "Thanchi" OR "Kuki-Chin")'
)


def fetch_gdelt_reports(
    query: str = DEFAULT_GDELT_QUERY,
    timespan: str = "7d",
    max_records: int = 50,
    timeout: float = 15.0,
) -> tuple[list[RawReport], list[str]]:
    """Query GDELT Doc 2.0 API for public global & regional coverage."""
    params = {
        "query": query,
        "mode": "ArtList",
        "maxrecords": str(max(1, min(max_records, 250))),
        "timespan": timespan,
        "format": "json",
        "sort": "DateDesc",
    }

    reports: list[RawReport] = []
    errors: list[str] = []
    headers = {"User-Agent": "CHT-OSINT-Intel/0.1 (+public-osint-aggregator)"}

    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
            resp = client.get(GDELT_DOC_ENDPOINT, params=params)
            if resp.status_code == 429:
                retry_after = min(5.0, float(resp.headers.get("Retry-After", "2") or 2))
                time.sleep(retry_after)
                resp = client.get(GDELT_DOC_ENDPOINT, params=params)
            resp.raise_for_status()
            payload = resp.json()

        for art in payload.get("articles", []):
            title = (art.get("title") or "").strip()
            url = (art.get("url") or "").strip()
            domain = (art.get("domain") or "GDELT Source").strip()
            lang = (art.get("language") or "en")[:2].lower()
            seendate = normalize_timestamp(art.get("seendate"))
            if not title or not url:
                continue
            reports.append(
                RawReport(
                    connector="gdelt",
                    source_name=f"GDELT:{domain}",
                    source_tier="gdelt",
                    url=url,
                    title=title,
                    summary=f"Published via {domain} (GDELT index).",
                    language=lang or "en",
                    published_at=seendate,
                )
            )
    except Exception as exc:
        errors.append(f"GDELT: {exc}")

    return reports, errors
