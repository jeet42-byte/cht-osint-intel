"""Unit tests for multilingual NLP extraction, geocoding, and confidence scoring."""

from cht_intel.nlp import (
    analyze_report,
    classify_event_type,
    compute_confidence,
    extract_actors,
    extract_location,
    is_cht_relevant,
)


def test_relevance_english_and_bengali() -> None:
    assert is_cht_relevant("Security forces conduct patrol in Ruma upazila of Bandarban")
    assert is_cht_relevant("সাজেক ও বাঘাইছড়িতে ভ্রমণ নিষেধাজ্ঞা জারি")
    assert not is_cht_relevant("Quarterly central bank monetary policy update in Dhaka")


def test_location_prefers_specific_upazila_over_district_sadar() -> None:
    loc = extract_location("Clashes reported in Thanchi upazila of Bandarban district")
    assert loc is not None
    assert loc.name == "Thanchi"
    assert loc.district == "Bandarban"


def test_location_bengali_matching() -> None:
    loc = extract_location("রাঙ্গামাটির বাঘাইছড়িতে সড়ক অবরোধ")
    assert loc is not None
    assert loc.name == "Baghaichhari"
    assert loc.district == "Rangamati"


def test_event_classification_and_actors() -> None:
    text = "Joint forces launched a raid in Ruma following a gunfight with KNF elements."
    primary, tags = classify_event_type(text)
    assert primary in {"security_operation", "armed_clash"}
    assert "security_operation" in tags
    assert "armed_clash" in tags
    actors = extract_actors(text)
    assert "KNF" in actors


def test_confidence_increases_with_corroboration() -> None:
    single = compute_confidence(["established_media"], 1)
    double = compute_confidence(["established_media", "regional_media"], 2)
    official = compute_confidence(["official", "established_media"], 2)
    assert double > single
    assert official > double


def test_analyze_report_builds_consistent_cluster_key() -> None:
    a = analyze_report(
        "Exchange of fire in Ruma",
        "Brief gunfight reported near Ruma Bazar",
        "2026-12-10T08:00:00+00:00",
    )
    b = analyze_report(
        "Firing incident in Ruma Bazar",
        "Another outlet confirms exchange of fire in Ruma",
        "2026-12-10T14:30:00+00:00",
    )
    assert a.relevant and b.relevant
    assert a.event_type == "armed_clash"
    assert b.event_type == "armed_clash"
    assert a.cluster_key == b.cluster_key
