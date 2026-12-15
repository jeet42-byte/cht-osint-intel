"""Multilingual (English/Bengali) event classification, CHT geocoding, and corroboration scoring."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from cht_intel.config import (
    CHT_GAZETTEER,
    CHT_RELEVANCE_TERMS,
    EVENT_TAXONOMY,
    PUBLIC_ACTORS,
    SOURCE_TIER_WEIGHTS,
    GeoPlace,
)

# Boundary-aware helper for ASCII acronyms/words while supporting Unicode Bengali substrings.
_ASCII_WORD_RE = re.compile(r"^[a-z0-9\s\-]+$", re.IGNORECASE)


def _contains_term(text_lower: str, term: str) -> bool:
    term_lower = term.lower()
    if _ASCII_WORD_RE.match(term_lower):
        pattern = rf"(?<![a-z0-9]){re.escape(term_lower)}(?![a-z0-9])"
        return re.search(pattern, text_lower) is not None
    return term_lower in text_lower


def is_cht_relevant(text: str) -> bool:
    """Return True if text references CHT districts, upazilas, or known regional security topics."""
    if not text:
        return False
    lowered = text.lower()
    return any(_contains_term(lowered, term) for term in CHT_RELEVANCE_TERMS)


def extract_location(text: str) -> GeoPlace | None:
    """Match the most specific CHT location mentioned in text (upazilas preferred over Sadar)."""
    if not text:
        return None
    lowered = text.lower()

    non_sadar_matches: list[GeoPlace] = []
    sadar_matches: list[GeoPlace] = []

    for place in CHT_GAZETTEER:
        if any(_contains_term(lowered, alias) for alias in place.aliases):
            if place.name.endswith("Sadar"):
                sadar_matches.append(place)
            else:
                non_sadar_matches.append(place)

    if non_sadar_matches:
        return non_sadar_matches[0]
    if sadar_matches:
        return sadar_matches[0]
    return None


def classify_event_type(text: str) -> tuple[str, list[str]]:
    """Classify text into an event category and return (primary_type, matched_tags)."""
    if not text:
        return "other_security_report", []
    lowered = text.lower()

    scores: dict[str, int] = {}
    matched_tags: list[str] = []

    for category, keywords in EVENT_TAXONOMY.items():
        hits = [kw for kw in keywords if _contains_term(lowered, kw)]
        if hits:
            scores[category] = len(hits)
            matched_tags.append(category)

    if not scores:
        return "other_security_report", []

    # Tie-break deterministically by taxonomy definition order
    primary = max(scores.items(), key=lambda item: item[1])[0]
    return primary, matched_tags


def extract_actors(text: str) -> list[str]:
    """Extract referenced public organizations/institutions (group-level only)."""
    if not text:
        return []
    lowered = text.lower()
    found: list[str] = []
    for actor in PUBLIC_ACTORS:
        if _contains_term(lowered, actor):
            found.append(actor)
    return found


def compute_confidence(source_tiers: list[str], unique_source_count: int) -> float:
    """Compute a 0.0-0.99 confidence score from source reliability and corroboration count."""
    if not source_tiers:
        return 0.25
    best_weight = max(SOURCE_TIER_WEIGHTS.get(tier, 0.5) for tier in source_tiers)
    corroboration_bonus = min(0.24, max(0, unique_source_count - 1) * 0.08)
    return round(min(0.99, best_weight + corroboration_bonus), 2)


def normalize_date_bucket(iso_timestamp: str) -> str:
    """Bucket timestamps into UTC dates (YYYY-MM-DD) for event clustering."""
    try:
        dt = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")
    except ValueError:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def build_cluster_key(
    event_type: str,
    district: str | None,
    location_name: str | None,
    published_at: str,
) -> str:
    """Create a deterministic cluster key to merge multi-source coverage of the same incident."""
    date_bucket = normalize_date_bucket(published_at)
    loc = location_name or district or "CHT-General"
    raw = f"{event_type}|{loc}|{date_bucket}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


@dataclass
class ExtractedIntel:
    relevant: bool
    event_type: str
    tags: list[str]
    actors: list[str]
    location: GeoPlace | None
    cluster_key: str


def analyze_report(title: str, summary: str, published_at: str, force_relevant: bool = False) -> ExtractedIntel:
    """Run full extraction pipeline on a raw report."""
    combined = f"{title or ''}\n{summary or ''}".strip()
    location = extract_location(combined)
    relevant = force_relevant or is_cht_relevant(combined) or (location is not None)
    event_type, tags = classify_event_type(combined)
    actors = extract_actors(combined)
    cluster_key = build_cluster_key(
        event_type=event_type,
        district=location.district if location else None,
        location_name=location.name if location else None,
        published_at=published_at,
    )
    return ExtractedIntel(
        relevant=relevant,
        event_type=event_type,
        tags=tags,
        actors=actors,
        location=location,
        cluster_key=cluster_key,
    )
