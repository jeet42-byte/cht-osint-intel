"""Offline sample public-source reports for CHT demo, testing, and baseline verification."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from cht_intel.connectors.base import RawReport


def get_sample_reports() -> list[RawReport]:
    """Return realistic multi-source public news/advisory samples for offline demonstration."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    d1 = (now - timedelta(days=1)).isoformat()
    d2 = (now - timedelta(days=2)).isoformat()
    d3 = (now - timedelta(days=3)).isoformat()
    d4 = (now - timedelta(days=5)).isoformat()

    return [
        RawReport(
            connector="sample_seed",
            source_name="The Daily Star - Bangladesh",
            source_tier="established_media",
            url="https://example.org/news/ruma-joint-operation-1",
            title="Joint forces launch combing operation in Ruma following armed clash",
            summary=(
                "Bangladesh Army and BGB launched a coordinated security operation in Ruma upazila "
                "of Bandarban after an exchange of fire involving KNF elements near a bridge."
            ),
            language="en",
            published_at=d1,
        ),
        RawReport(
            connector="sample_seed",
            source_name="Prothom Alo (English)",
            source_tier="established_media",
            url="https://example.org/news/ruma-clash-corroboration",
            title="Exchange of fire reported near Ruma Bazar in Bandarban",
            summary=(
                "Local administration confirmed a gunfight and brief exchange of fire between KNF "
                "elements and patrol units near Ruma Bazar."
            ),
            language="en",
            published_at=d1,
        ),
        RawReport(
            connector="sample_seed",
            source_name="Dhaka Tribune",
            source_tier="established_media",
            url="https://example.org/news/ruma-clash-followup",
            title="Gunfight erupts near Ruma Bazar; patrol units respond",
            summary=(
                "Witnesses reported an exchange of fire and ambush attempt in Ruma upazila of Bandarban."
            ),
            language="en",
            published_at=d1,
        ),
        RawReport(
            connector="sample_seed",
            source_name="ISPR Official Bulletin",
            source_tier="official",
            url="https://example.org/official/ispr-thanchi-advisory",
            title="ISPR statement: security alert and arms recovery in Thanchi",
            summary=(
                "ISPR issued a press release reporting recovery of ammunition during a raid "
                "in Thanchi upazila of Bandarban and advised travelers to follow checkpoints."
            ),
            language="en",
            published_at=d2,
        ),
        RawReport(
            connector="sample_seed",
            source_name="Regional CHT Desk (BN)",
            source_tier="regional_media",
            url="https://example.org/bn/sajek-tourist-restriction",
            title="সাজেক ও বাঘাইছড়িতে পর্যটক ভ্রমণ নিষেধাজ্ঞা ও যান চলাচল বন্ধ",
            summary=(
                "রাঙ্গামাটির বাঘাইছড়ি ও সাজেক সড়কে সাময়িক ভ্রমণ নিষেধাজ্ঞা ও অবরোধের কারণে যান চলাচল বন্ধ রয়েছে।"
            ),
            language="bn",
            published_at=d2,
        ),
        RawReport(
            connector="sample_seed",
            source_name="Dhaka Tribune",
            source_tier="established_media",
            url="https://example.org/news/rowangchhari-abduction-report",
            title="Two contractors abducted for ransom in Rowangchhari, police say",
            summary=(
                "Police in Bandarban initiated a search after suspected armed extortionists "
                "abducted two road-construction workers in Rowangchhari."
            ),
            language="en",
            published_at=d3,
        ),
        RawReport(
            connector="sample_seed",
            source_name="BDNews24",
            source_tier="established_media",
            url="https://example.org/news/dighinala-section-144",
            title="Section 144 imposed in Dighinala after clashes and market shutdown",
            summary=(
                "District administration imposed Section 144 in Dighinala upazila of Khagrachhari "
                "following clashes and roadblocks; displaced families took temporary shelter."
            ),
            language="en",
            published_at=d4,
        ),
    ]
