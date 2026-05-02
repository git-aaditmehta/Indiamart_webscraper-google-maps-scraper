"""
Test: CSV Backup

Verifies file creation, append-not-overwrite, no duplicate headers,
phone lookup, row count, and daily backup copy.

Run from project root:  python tests/test_backup.py
"""

import sys
import csv
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from output.backup import CSVBackup

TEST_CSV = Path("data/test_backup.csv")

SAMPLE_LEADS = [
    {
        "business_name": "Sharma Wholesale",
        "phone": "9111111111",
        "city": "Mumbai",
        "source": "test",
        "lead_temperature": "HOT",
        "confidence_score": "0.9",
    },
    {
        "business_name": "Priya Fancy Store",
        "phone": "9222222222",
        "city": "Delhi",
        "source": "test",
        "lead_temperature": "WARM",
        "confidence_score": "0.65",
    },
    {
        "business_name": "Kumar Accessories",
        "phone": "9333333333",
        "city": "Surat",
        "source": "test",
        "lead_temperature": "COLD",
        "confidence_score": "0.45",
    },
]


def run():
    print("\n--- CSV Backup Test ---\n")

    # Clean slate
    if TEST_CSV.exists():
        TEST_CSV.unlink()

    backup = CSVBackup(path=TEST_CSV)

    # 1. File created with header
    assert TEST_CSV.exists(), "CSV file not created"
    with TEST_CSV.open(encoding="utf-8") as f:
        first_line = f.readline().strip()
    assert "business_name" in first_line, "Header row missing"
    assert backup.get_row_count() == 0, "New file should have 0 data rows"
    print("  [OK] CSV file created with correct header row")

    # 2. Write 5 leads across two batches
    backup.write_batch(SAMPLE_LEADS[:2])
    backup.write_lead(SAMPLE_LEADS[2])
    assert backup.get_row_count() == 3, \
        f"Expected 3 rows, got {backup.get_row_count()}"
    print("  [OK] write_batch() + write_lead() appended 3 rows")

    # 3. Run again (simulate restart) -- should append, not overwrite
    backup2 = CSVBackup(path=TEST_CSV)
    backup2.write_batch(SAMPLE_LEADS[:2])
    assert backup2.get_row_count() == 5, \
        f"Expected 5 rows after second write, got {backup2.get_row_count()}"

    # Verify header appears exactly once
    with TEST_CSV.open(encoding="utf-8") as f:
        content = f.read()
    header_count = content.count("business_name")
    assert header_count == 1, \
        f"Header duplicated! Found {header_count} occurrences"
    print("  [OK] Append-not-overwrite: header appears exactly once, data accumulates")

    # 4. get_all_phones() for dedup fallback
    phones = backup2.get_all_phones()
    assert "9111111111" in phones
    assert "9222222222" in phones
    assert "9333333333" in phones
    print(f"  [OK] get_all_phones() returned {len(phones)} phones")

    # 5. daily_backup()
    daily = backup2.daily_backup()
    assert daily is not None and daily.exists(), "Daily backup file not created"
    print(f"  [OK] daily_backup() created: {daily.name}")

    # 6. Data integrity -- check a specific row
    with TEST_CSV.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["business_name"] == "Sharma Wholesale"
    assert rows[0]["phone"] == "9111111111"
    assert rows[0]["written_at"] != "", "written_at should be populated"
    print("  [OK] Data integrity: columns and values correct")

    # Cleanup
    TEST_CSV.unlink()
    if daily and daily.exists():
        daily.unlink()

    print("\n  ALL TESTS PASSED - CSV Backup working correctly\n")


if __name__ == "__main__":
    run()
