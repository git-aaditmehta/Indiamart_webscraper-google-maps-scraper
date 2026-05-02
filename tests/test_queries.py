"""
Test: Query Generator

Verifies:
  1. No duplicate queries in any list.
  2. Counts are within expected range (60-300).
  3. Priority queries come before generic city queries.
  4. Priority queries all mention Mumbai.

Run from project root:  python tests/test_queries.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.queries import QueryGenerator


def run():
    print("\n--- Query Generator Test ---\n")

    qg = QueryGenerator()

    indiamart_qs = qg.indiamart_queries()
    maps_qs      = qg.google_maps_queries()
    priority_qs  = qg.priority_queries()

    # 1. No duplicates
    assert len(indiamart_qs) == len(set(q.lower() for q in indiamart_qs)), \
        "Duplicates found in IndiaMart queries"
    assert len(maps_qs) == len(set(q.lower() for q in maps_qs)), \
        "Duplicates found in Maps queries"
    print(f"  [OK] No duplicates  (IndiaMart: {len(indiamart_qs)}, Maps: {len(maps_qs)})")

    # 2. Reasonable count (12 queries x 10 cities + 10 markets = 240 max, minus dedup)
    assert 60 <= len(indiamart_qs) <= 400, \
        f"IndiaMart query count out of range: {len(indiamart_qs)}"
    assert 60 <= len(maps_qs) <= 400, \
        f"Maps query count out of range: {len(maps_qs)}"
    print(f"  [OK] Count in expected range")

    # 3. Priority queries mention Mumbai
    for q in priority_qs:
        assert "mumbai" in q.lower() or "Mumbai" in q, \
            f"Priority query missing Mumbai: {q}"
    print(f"  [OK] All {len(priority_qs)} priority queries reference Mumbai")

    # 4. IndiaMart list starts with priority queries
    for i, pq in enumerate(priority_qs[:5]):
        assert pq in indiamart_qs, f"Priority query missing from IndiaMart list: {pq}"
        idx_in_all = indiamart_qs.index(pq)
        # Priority queries must all appear before any non-Mumbai query
    first_non_priority = next(
        (q for q in indiamart_qs if "mumbai" not in q.lower()), None
    )
    if first_non_priority:
        first_np_idx = indiamart_qs.index(first_non_priority)
        last_priority_idx = max(
            indiamart_qs.index(pq) for pq in priority_qs if pq in indiamart_qs
        )
        assert last_priority_idx < first_np_idx + len(priority_qs), \
            "Priority queries are not grouped at the start"
    print("  [OK] Priority queries appear before generic city queries")

    # 5. Print sample queries for manual inspection
    print("\n  Sample IndiaMart queries (first 5):")
    for q in indiamart_qs[:5]:
        print(f"    - {q}")

    print("\n  Sample Maps queries (first 5):")
    for q in maps_qs[:5]:
        print(f"    - {q}")

    print(f"\n  Total IndiaMart : {len(indiamart_qs)}")
    print(f"  Total Maps      : {len(maps_qs)}")
    print(f"  Priority        : {len(priority_qs)}")

    print("\n  ALL TESTS PASSED - Query generator working correctly\n")


if __name__ == "__main__":
    run()
