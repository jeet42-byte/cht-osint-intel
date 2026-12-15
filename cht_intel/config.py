"""Configuration, CHT gazetteer, source reliability tiers, and event taxonomy."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = Path(os.getenv("CHT_INTEL_DB_PATH", str(BASE_DIR / "data" / "cht_intel.db")))


@dataclass(frozen=True)
class GeoPlace:
    name: str
    district: str
    lat: float
    lon: float
    aliases: tuple[str, ...]


# Gazetteer covering the three Chittagong Hill Tracts (CHT) districts and key upazilas/towns.
# Coordinates are approximate administrative centers for situational mapping.
CHT_GAZETTEER: tuple[GeoPlace, ...] = (
    # Bandarban District
    GeoPlace("Bandarban Sadar", "Bandarban", 22.1953, 92.2184, ("bandarban", "বান্দরবান", "bandarban sadar")),
    GeoPlace("Ruma", "Bandarban", 22.0525, 92.4150, ("ruma", "রুমা", "ruma bazar")),
    GeoPlace("Thanchi", "Bandarban", 21.7875, 92.4292, ("thanchi", "থানচি")),
    GeoPlace("Rowangchhari", "Bandarban", 22.1764, 92.3458, ("rowangchhari", "roangchhari", "রোয়াংছড়ি")),
    GeoPlace("Alikadam", "Bandarban", 21.6625, 92.3056, ("alikadam", "আলীকদম")),
    GeoPlace("Lama", "Bandarban", 21.7819, 92.2014, ("lama", "লামা")),
    GeoPlace("Naikhongchhari", "Bandarban", 21.4167, 92.1833, ("naikhongchhari", "নাইক্ষ্যংছড়ি")),
    # Rangamati District
    GeoPlace("Rangamati Sadar", "Rangamati", 22.6533, 92.1789, ("rangamati", "রাঙ্গামাটি", "রাঙামাটি")),
    GeoPlace("Baghaichhari", "Rangamati", 23.1650, 92.1950, ("baghaichhari", "বাঘাইছড়ি", "sajek", "সাজেক")),
    GeoPlace("Barkal", "Rangamati", 22.7333, 92.3667, ("barkal", "বরকল")),
    GeoPlace("Belaichhari", "Rangamati", 22.4667, 92.3833, ("belaichhari", "বিলাইছড়ি")),
    GeoPlace("Juraichhari", "Rangamati", 22.6667, 92.4167, ("juraichhari", "জুরাছড়ি")),
    GeoPlace("Kaptai", "Rangamati", 22.5000, 92.2167, ("kaptai", "কাপ্তাই")),
    GeoPlace("Kawkhali", "Rangamati", 22.5833, 92.0333, ("kawkhali", "কাউখালী")),
    GeoPlace("Langadu", "Rangamati", 22.9667, 92.1500, ("langadu", "লংগদু")),
    GeoPlace("Naniarchar", "Rangamati", 22.8500, 92.1167, ("naniarchar", "নানিয়ারচর")),
    GeoPlace("Rajasthali", "Rangamati", 22.3833, 92.2167, ("rajasthali", "রাজস্থলী")),
    # Khagrachhari District
    GeoPlace("Khagrachhari Sadar", "Khagrachhari", 23.1193, 91.9847, ("khagrachhari", "khagrachari", "খাগড়াছড়ি")),
    GeoPlace("Dighinala", "Khagrachhari", 23.2250, 92.0417, ("dighinala", "দীঘিনালা")),
    GeoPlace("Panchhari", "Khagrachhari", 23.2833, 91.9167, ("panchhari", "পানছড়ি")),
    GeoPlace("Mahalchhari", "Khagrachhari", 22.9000, 92.0167, ("mahalchhari", "মহালছড়ি")),
    GeoPlace("Matiranga", "Khagrachhari", 23.0417, 91.8750, ("matiranga", "মাটিরাঙ্গা")),
    GeoPlace("Manikchhari", "Khagrachhari", 22.8333, 91.8333, ("manikchhari", "মানিকছড়ি")),
    GeoPlace("Ramgarh", "Khagrachhari", 22.9667, 91.7000, ("ramgarh", "রামগড়")),
    GeoPlace("Lakshmichhari", "Khagrachhari", 22.7833, 91.9000, ("lakshmichhari", "লক্ষ্মীছড়ি")),
    GeoPlace("Guimara", "Khagrachhari", 22.9500, 91.8500, ("guimara", "গুইমারা")),
)

# Event-centric taxonomy: tracks incidents, disruptions, and official statements.
EVENT_TAXONOMY: dict[str, tuple[str, ...]] = {
    "armed_clash": (
        "gunfight", "exchange of fire", "clash", "ambush", "firing", "shootout",
        "armed encounter", "attack", "explosion", "ied", "bomb",
        "বন্দুকযুদ্ধ", "গুলি", "সংঘর্ষ", "হামলা", "বিস্ফোরণ",
    ),
    "abduction_extortion": (
        "abducted", "kidnapped", "abduction", "kidnapping", "hostage", "ransom",
        "extortion", "toll collection", "bank robbery", "looted",
        "অপহরণ", "মুক্তিপণ", "চাঁদাবাজি", "ডাকাতি", "জিম্মি",
    ),
    "security_operation": (
        "joint forces", "security forces", "army", "bgb", "rab", "police",
        "combing operation", "raid", "arrested", "recovered arms", "ammunition",
        "যৌথ বাহিনী", "অভিযান", "সেনাবাহিনী", "বিজিবি", "র‍্যাব", "গ্রেপ্তার", "অস্ত্র উদ্ধার",
    ),
    "disruption_blockade": (
        "blockade", "hartal", "roadblock", "traffic halted", "curfew", "section 144",
        "network outage", "telecom", "shutdown", "suspended", "tourist restriction",
        "অবরোধ", "হরতাল", "যান চলাচল বন্ধ", "১৪৪ ধারা", "ভ্রমণ নিষেধাজ্ঞা",
    ),
    "displacement_humanitarian": (
        "displaced", "fled", "shelter", "relief", "evacuated", "refugee", "camp",
        "বাস্তুচ্যুত", "আশ্রয়", "ত্রাণ", "পালিয়ে",
    ),
    "official_advisory": (
        "advisory", "press release", "ispr", "home ministry", "deputy commissioner",
        "directive", "warning", "alert", "statement",
        "বিজ্ঞপ্তি", "আইএসপিআর", "স্বরাষ্ট্র মন্ত্রণালয়", "সতর্কতা", "নির্দেশনা",
    ),
}

# Public organizations/actors referenced in news reporting (strictly group/institutional level, never ethnicity).
PUBLIC_ACTORS: tuple[str, ...] = (
    "KNF",
    "Kuki-Chin National Front",
    "KNA",
    "PCJSS",
    "UPDF",
    "MNP",
    "Bangladesh Army",
    "BGB",
    "RAB",
    "Bangladesh Police",
    "ISPR",
)

# Relevance keywords used to filter general national news feeds to CHT regional security.
CHT_RELEVANCE_TERMS: tuple[str, ...] = (
    "chittagong hill tracts", "cht", "bandarban", "rangamati", "khagrachhari",
    "khagrachari", "ruma", "thanchi", "rowangchhari", "baghaichhari", "sajek",
    "dighinala", "panchhari", "alikadam", "lama", "knf", "updf", "pcjss",
    "পার্বত্য চট্টগ্রাম", "বান্দরবান", "রাঙ্গামাটি", "রাঙামাটি", "খাগড়াছড়ি",
    "রুমা", "থানচি", "রোয়াংছড়ি", "সাজেক", "বাঘাইছড়ি",
)


@dataclass(frozen=True)
class RSSSource:
    name: str
    url: str
    reliability_tier: str  # "official" | "established_media" | "regional_media" | "social_public"
    language: str


DEFAULT_RSS_SOURCES: tuple[RSSSource, ...] = (
    RSSSource(
        name="The Daily Star - Bangladesh",
        url="https://www.thedailystar.net/rss.xml",
        reliability_tier="established_media",
        language="en",
    ),
    RSSSource(
        name="Prothom Alo (English)",
        url="https://en.prothomalo.com/feed",
        reliability_tier="established_media",
        language="en",
    ),
    RSSSource(
        name="Prothom Alo (Bengali)",
        url="https://www.prothomalo.com/feed",
        reliability_tier="established_media",
        language="bn",
    ),
    RSSSource(
        name="The Business Standard",
        url="https://www.tbsnews.net/rss.xml",
        reliability_tier="established_media",
        language="en",
    ),
    RSSSource(
        name="JagoNews24 (Bengali)",
        url="https://www.jagonews24.com/rss/rss.xml",
        reliability_tier="established_media",
        language="bn",
    ),
    RSSSource(
        name="Bangladesh Pratidin (Bengali)",
        url="https://www.bd-pratidin.com/rss.xml",
        reliability_tier="established_media",
        language="bn",
    ),
    RSSSource(
        name="IPNewsBD (CHT Regional)",
        url="https://www.ipnewsbd.com/feed/",
        reliability_tier="regional_media",
        language="bn",
    ),
    RSSSource(
        name="Google News CHT (EN)",
        url="https://news.google.com/rss/search?q=Bandarban+OR+Rangamati+OR+Khagrachhari+OR+%22Chittagong+Hill+Tracts%22&hl=en-BD&gl=BD&ceid=BD:en",
        reliability_tier="regional_media",
        language="en",
    ),
    RSSSource(
        name="Google News CHT (BN)",
        url="https://news.google.com/rss/search?q=%E0%A6%AC%E0%A6%BE%E0%A6%A8%E0%A7%8D%E0%A6%A6%E0%A6%B0%E0%A6%AC%E0%A6%BE%E0%A6%A8+OR+%E0%A6%B0%E0%A6%BE%E0%A6%99%E0%A7%8D%E0%A6%97%E0%A6%BE%E0%A6%AE%E0%A6%BE%E0%A6%9F%E0%A6%BF+OR+%E0%A6%96%E0%A6%BE%E0%A6%97%E0%A7%9C%E0%A6%BE%E0%A6%9B%E0%A7%9C%E0%A6%BF&hl=bn&gl=BD&ceid=BD:bn",
        reliability_tier="regional_media",
        language="bn",
    ),
    RSSSource(
        name="Google News KNF/Ruma/Thanchi (EN)",
        url="https://news.google.com/rss/search?q=KNF+OR+%22Kuki-Chin%22+OR+Ruma+OR+Thanchi+OR+Rowangchhari&hl=en-BD&gl=BD&ceid=BD:en",
        reliability_tier="regional_media",
        language="en",
    ),
    RSSSource(
        name="Google News KNF/Ruma/Thanchi (BN)",
        url="https://news.google.com/rss/search?q=KNF+OR+%E0%A6%95%E0%A7%81%E0%A6%95%E0%A6%BF-%E0%A6%9A%E0%A6%BF%E0%A6%A8+OR+%E0%A6%B0%E0%A7%81%E0%A6%AE%E0%A6%BE+OR+%E0%A6%A5%E0%A6%BE%E0%A6%A8%E0%A6%9A%E0%A6%BF&hl=bn&gl=BD&ceid=BD:bn",
        reliability_tier="regional_media",
        language="bn",
    ),
)

SOURCE_TIER_WEIGHTS: dict[str, float] = {
    "official": 0.90,
    "acled": 0.90,
    "established_media": 0.72,
    "regional_media": 0.60,
    "gdelt": 0.65,
    "analyst_manual": 0.70,
    "social_public": 0.35,
}
