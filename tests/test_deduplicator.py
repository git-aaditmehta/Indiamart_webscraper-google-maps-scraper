"""
Test: Deduplicator

Verifies all three dedup layers plus within-batch dedup and stats accuracy.
Run from project root:  python tests/test_deduplicator.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from processors.deduplicator import Deduplicator


def _lead(name, phone="", city="Mumbai", address=""):
    return {
        "business_name": name,
        "phone": phone,
        "city": city,
        "full_address": address,
    }


def run():
    print("\n--- Deduplicator Test ---\n")

    dedup = Deduplicator()

    # Seed existing leads
    existing = [
        _lead("Sharma Hair Accessories", phone="9123456789", city="Mumbai",
              address="Shop 12, Crawford Market, Mumbai"),
        _lead("Gupta Fancy Store", phone="9234567890", city="Delhi",
              address="45 Karol Bagh, New Delhi"),
    ]
    dedup.load_existing(existing)

    # -- Test Layer 1: exact phone duplicate --
    dup_phone = _lead("Sharma Accessories New", phone="9123456789", city="Mumbai")
    assert dedup.is_duplicate(dup_phone), "Layer 1: phone duplicate not detected"
    print("  [OK] Layer 1: exact phone duplicate detected")

    # -- Test Layer 1: country code variation (91 prefix) --
    dup_cc = _lead("Gupta Fancy", phone="919234567890", city="Delhi")
    assert dedup.is_duplicate(dup_cc), "Layer 1: +91 prefix not normalised"
    print("  [OK] Layer 1: +91 country code normalised correctly")

    # -- Test Layer 2: fuzzy name + same city --
    dup_name = _lead("Sharma Hair Acessories", phone="9000000099", city="Mumbai",
                     address="completely different address")
    assert dedup.is_duplicate(dup_name), "Layer 2: fuzzy name duplicate not detected"
    print("  [OK] Layer 2: fuzzy name match detected (typo variation)")

    # -- Test Layer 2: same name but different city -- should NOT be duplicate --
    diff_city = _lead("Sharma Hair Accessories", phone="9000000098", city="Delhi",
                      address="some address in Delhi")
    assert not dedup.is_duplicate(diff_city), \
        "Layer 2: different-city lead incorrectly flagged as duplicate"
    print("  [OK] Layer 2: same name, different city = NOT duplicate (correct)")

    # -- Test Layer 3: high address similarity --
    dup_addr = _lead("New Sharma Traders", phone="9000000097", city="Mumbai",
                     address="Shop 12, Crawford Market, Mumbai, 400001")
    assert dedup.is_duplicate(dup_addr), "Layer 3: address duplicate not detected"
    print("  [OK] Layer 3: address similarity duplicate detected")

    # -- Test genuine new lead --
    new_lead = _lead("Kumar Accessories", phone="9111111111", city="Surat",
                     address="Ring Road, Surat")
    assert not dedup.is_duplicate(new_lead), "Genuine new lead incorrectly flagged"
    print("  [OK] Genuine new lead passes through correctly")

    # -- Test deduplicate_batch with within-batch duplicates --
    dedup2 = Deduplicator()
    batch = [
        _lead("Alpha Wholesale",  phone="9300000001", city="Mumbai"),
        _lead("Alpha Wholesale",  phone="9300000001", city="Mumbai"),  # exact duplicate
        _lead("Beta Fancy Store", phone="9300000002", city="Delhi"),
        _lead("Beta Fancy Store", phone="9300000002", city="Delhi"),  # exact duplicate
        _lead("Gamma Traders",    phone="9300000003", city="Surat"),   # unique
    ]
    result = dedup2.deduplicate_batch(batch)
    assert len(result) == 3, f"Expected 3 unique leads, got {len(result)}"
    print(f"  [OK] deduplicate_batch: 5 leads -> 3 unique (2 duplicates removed)")

    # -- Check stats --
    stats = dedup2.get_duplicate_stats()
    assert stats["total_checked"] == 5
    assert stats["unique_kept"] == 3
    print(f"  [OK] Stats accurate: {stats}")

    print("\n  ALL TESTS PASSED - Deduplicator working correctly\n")


if __name__ == "__main__":
    run()
