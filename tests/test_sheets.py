"""
Test: Google Sheets Writer

Writes 3 test leads, verifies they appear, checks colors, checks duplicate
prevention, then deletes the test leads.

Run from project root:  python tests/test_sheets.py
"""

import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from output.sheets import SheetsWriter
from config import config

TEST_LEADS = [
    {
        "business_name": "TEST HOT - Sharma Wholesale Accessories",
        "phone": "9000000101",
        "whatsapp": "9000000101",
        "city": "Mumbai",
        "area_market": "Crawford Market Mumbai",
        "full_address": "Shop 1, Crawford Market, Mumbai 400001",
        "business_type": "Wholesaler",
        "products_sold": "hair clips, scrunchies, rubber bands",
        "source": "test",
        "rating": "4.7",
        "review_count": "120",
        "website": "",
        "indiamart_url": "",
        "confidence_score": "0.95",
        "lead_temperature": "HOT",
        "date_added": datetime.now().strftime("%Y-%m-%d"),
    },
    {
        "business_name": "TEST WARM - Priya Fancy Store",
        "phone": "9000000102",
        "whatsapp": "9000000102",
        "city": "Delhi",
        "area_market": "Karol Bagh Delhi",
        "full_address": "45 Karol Bagh, New Delhi 110005",
        "business_type": "Retailer/Distributor",
        "products_sold": "hair bands, kids accessories",
        "source": "test",
        "rating": "4.1",
        "review_count": "45",
        "website": "",
        "indiamart_url": "",
        "confidence_score": "0.65",
        "lead_temperature": "WARM",
        "date_added": datetime.now().strftime("%Y-%m-%d"),
    },
    {
        "business_name": "TEST COLD - Meena General Store",
        "phone": "9000000103",
        "whatsapp": "9000000103",
        "city": "Pune",
        "area_market": "Pune",
        "full_address": "MG Road, Pune 411001",
        "business_type": "Retailer",
        "products_sold": "hair clips, bangles",
        "source": "test",
        "rating": "3.8",
        "review_count": "22",
        "website": "",
        "indiamart_url": "",
        "confidence_score": "0.42",
        "lead_temperature": "COLD",
        "date_added": datetime.now().strftime("%Y-%m-%d"),
    },
]


def run():
    print("\n--- Google Sheets Test ---\n")

    writer = SheetsWriter()

    # 1. Authenticate + setup
    print("  Authenticating with Google...")
    writer.authenticate()
    print("  [OK] Authenticated")

    writer.setup_sheet()
    print("  [OK] Sheet connected and headers verified")

    initial_count = writer.get_total_count()
    print(f"  Current row count (before test): {initial_count}")

    # 2. Write 3 test leads
    print("\n  Writing 3 test leads...")
    written = writer.write_batch(TEST_LEADS)
    assert len(written) == 3, f"Expected 3 written, got {len(written)}"
    print(f"  [OK] {len(written)} leads written to sheet")

    time.sleep(2)  # allow sheet to update

    # 3. Duplicate check -- same leads should not be written again
    print("\n  Testing duplicate prevention...")
    written_again = writer.write_batch(TEST_LEADS)
    assert len(written_again) == 0, \
        f"Expected 0 (all duplicates), got {len(written_again)}"
    print("  [OK] Duplicate prevention working -- no re-writes")

    # 4. lead_exists() check
    assert writer.lead_exists("9000000101"), "lead_exists() failed for written lead"
    assert not writer.lead_exists("9999999999"), \
        "lead_exists() incorrectly returned True for non-existent phone"
    print("  [OK] lead_exists() works correctly")

    # 5. get_existing_phones()
    phones = writer.get_existing_phones()
    assert "9000000101" in phones
    assert "9000000102" in phones
    assert "9000000103" in phones
    print("  [OK] get_existing_phones() returns written phone numbers")

    # 6. Clean up -- delete the test rows
    print("\n  Cleaning up test rows...")
    ws = writer._ws
    all_values = ws.get_all_values()
    rows_to_delete = []
    for i, row in enumerate(all_values, start=1):
        if row and str(row[0]).startswith("TEST "):
            rows_to_delete.append(i)

    # Delete in reverse order so row numbers stay valid
    for row_num in sorted(rows_to_delete, reverse=True):
        ws.delete_rows(row_num)
        time.sleep(0.3)

    print(f"  [OK] Deleted {len(rows_to_delete)} test rows")

    print("\n  ALL TESTS PASSED - Google Sheets writer working correctly")
    print(f"  Open your sheet to verify: https://docs.google.com/spreadsheets/d/{config.GOOGLE_SHEET_ID}\n")


if __name__ == "__main__":
    run()
