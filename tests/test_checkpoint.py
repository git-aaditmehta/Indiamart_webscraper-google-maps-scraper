"""
Test: Checkpoint System

Simulates a crash mid-run and verifies that:
  1. A new checkpoint is created correctly.
  2. Queries are marked complete and persist to disk.
  3. A fresh Checkpoint instance (simulated restart) sees the saved data.
  4. Resume point is accurate.
  5. is_query_done() returns correct results.

Run from project root:  python tests/test_checkpoint.py
"""

import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.checkpoint import Checkpoint
from config import config

# Use a test-specific checkpoint file so we don't stomp on real data
TEST_CP_PATH = config.DATA_DIR / "test_checkpoint.json"


def run():
    print("\n--- Checkpoint System Test ---\n")
    failures = []

    # -- Clean slate --
    if TEST_CP_PATH.exists():
        TEST_CP_PATH.unlink()

    cp = Checkpoint(path=TEST_CP_PATH)

    # 1. Create fresh checkpoint
    data = cp.create_checkpoint()
    assert TEST_CP_PATH.exists(), "checkpoint file not created"
    assert data["session_id"], "session_id missing"
    assert data["status"] == "running", "status should be 'running'"
    print("  [OK] create_checkpoint() works")

    # 2. Mark 3 queries complete
    queries = [
        "hair accessories wholesaler in Mumbai",
        "hair clips bulk supplier in Delhi",
        "kids hair accessories supplier in Surat",
    ]
    for q in queries:
        cp.mark_query_complete(q)

    assert cp.data["queries_completed"] == 3
    for q in queries:
        assert cp.is_query_done(q), f"query should be done: {q}"
    print("  [OK] mark_query_complete() + is_query_done() work")

    # 3. Mark one query failed
    cp.mark_query_failed("bad query xyz", "HTTP 503")
    assert cp.data["queries_failed"] == 1
    print("  [OK] mark_query_failed() works")

    # 4. Simulate crash -- create new Checkpoint instance (no data in memory)
    cp2 = Checkpoint(path=TEST_CP_PATH)
    loaded = cp2.load_checkpoint()
    assert loaded is not None, "load_checkpoint() returned None"
    assert loaded["queries_completed"] == 3, "completed count wrong after reload"
    assert loaded["queries_failed"] == 1, "failed count wrong after reload"
    for q in queries:
        assert cp2.is_query_done(q), f"query lost after reload: {q}"
    print("  [OK] Crash-and-reload: all data survived")

    # 5. Resume point
    cp2.update_query_index(3)
    cp3 = Checkpoint(path=TEST_CP_PATH)
    cp3.load_checkpoint()
    assert cp3.get_resume_point() == 3, "resume point incorrect"
    print("  [OK] get_resume_point() returns correct index")

    # 6. Increment lead counters
    cp3.increment_leads(found=10, written=8, filtered=2, deduped=1)
    assert cp3.data["leads_found"] == 10
    assert cp3.data["leads_written_to_sheets"] == 8
    print("  [OK] increment_leads() works")

    # 7. load_or_create on existing file returns existing
    cp4 = Checkpoint(path=TEST_CP_PATH)
    result = cp4.load_or_create()
    assert result["leads_found"] == 10, "load_or_create should return existing"
    print("  [OK] load_or_create() returns existing checkpoint")

    # 8. Reset
    cp4.reset_checkpoint()
    assert not TEST_CP_PATH.exists(), "checkpoint file should be deleted after reset"
    print("  [OK] reset_checkpoint() deletes file")

    print("\n  ALL TESTS PASSED - Checkpoint system working correctly\n")


if __name__ == "__main__":
    run()
