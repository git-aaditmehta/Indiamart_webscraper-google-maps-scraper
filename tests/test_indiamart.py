"""
Test: IndiaMart Scraper

Phase 1: Login (OTP if cookies.json missing)
Phase 2: Scrape ONE query, first page only
Prints results -- does NOT write to Sheet or CSV.

Run from project root:  python tests/test_indiamart.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from scrapers.indiamart import IndiaMartScraper
from config import config


def run():
    print("\n--- IndiaMart Scraper Test ---\n")

    if config.COOKIES_PATH.exists():
        print("  cookies.json found -- will skip OTP login")
    else:
        print("  No cookies.json -- OTP login required")
        print(f"  Phone: {config.INDIAMART_PHONE}")

    scraper = IndiaMartScraper()
    try:
        # Login
        ok = scraper.login()
        assert ok, "Login failed -- check OTP or cookies"
        print("\n  [OK] Login successful\n")
        assert config.COOKIES_PATH.exists(), "cookies.json not created after login"
        print("  [OK] cookies.json saved")

        # Scrape one query, one page only
        print("\n  Scraping query: 'hair accessories wholesaler Mumbai' (page 1 only)")
        leads = scraper.scrape_query(
            "hair accessories wholesaler Mumbai",
            max_pages=1,
        )

        print(f"\n  Results: {len(leads)} qualified leads\n")
        if leads:
            print(f"  {'#':<4} {'Name':<40} {'Phone':<14} {'Score':<7} {'Temp'}")
            print("  " + "-" * 75)
            for i, lead in enumerate(leads, 1):
                print(
                    f"  {i:<4} {lead['business_name'][:38]:<40} "
                    f"{lead['phone'] or 'N/A':<14} "
                    f"{lead['confidence_score']:<7} "
                    f"{lead['lead_temperature']}"
                )

        # Basic validation
        for lead in leads:
            assert "business_name" in lead and lead["business_name"]
            assert lead["source"] == "indiamart"
            assert "confidence_score" in lead
            assert "lead_temperature" in lead

        print("\n  [OK] All lead fields present and valid")
        print("\n  ALL TESTS PASSED - IndiaMart scraper working correctly\n")

    finally:
        scraper.close()
        print("  Browser closed.")


if __name__ == "__main__":
    run()
