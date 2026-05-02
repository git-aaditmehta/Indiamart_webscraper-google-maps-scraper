"""
Test: Google Maps Scraper

Runs ONE query only against the live API and prints results.
Does NOT write to Sheet or CSV.

Expected: at least 1 result (ideally 5+), phones present, no salons.

Run from project root:  python tests/test_google_maps.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from scrapers.google_maps import GoogleMapsScraper


def run():
    print("\n--- Google Maps Scraper Test ---\n")
    print("  Running ONE query: 'hair accessories wholesaler in Mumbai'\n")

    scraper = GoogleMapsScraper()
    leads = scraper.scrape_query("hair accessories wholesaler in Mumbai")

    print(f"\n  Results: {len(leads)} qualified leads found\n")
    print(f"  {'#':<4} {'Name':<40} {'Phone':<14} {'Score':<7} {'Temp':<6} {'City'}")
    print("  " + "-" * 82)

    for i, lead in enumerate(leads, 1):
        print(
            f"  {i:<4} {lead['business_name'][:38]:<40} "
            f"{lead['phone'] or 'N/A':<14} "
            f"{lead['confidence_score']:<7} "
            f"{lead['lead_temperature']:<6} "
            f"{lead['city']}"
        )

    # Basic assertions
    assert len(leads) >= 1, (
        "Expected at least 1 result. "
        "Check API key or network connection."
    )
    print(f"\n  [OK] At least 1 result returned")

    # Verify no rejected businesses slipped through
    bad_keywords = ["salon", "wig", "spa", "parlour", "extension"]
    for lead in leads:
        combined = (
            lead["business_name"] + " " + lead.get("description", "")
        ).lower()
        for kw in bad_keywords:
            assert kw not in combined, (
                f"Filter failure: '{lead['business_name']}' contains '{kw}'"
            )
    print("  [OK] Filter working -- no salons/wigs in results")

    # Verify all required fields present
    for lead in leads:
        assert "business_name" in lead
        assert "city" in lead
        assert "confidence_score" in lead
        assert "lead_temperature" in lead
        assert "source" in lead and lead["source"] == "google_maps"
    print("  [OK] All required fields present in each lead")

    print("\n  ALL TESTS PASSED - Google Maps scraper working correctly\n")


if __name__ == "__main__":
    run()
