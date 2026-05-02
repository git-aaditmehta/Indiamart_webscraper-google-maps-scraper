"""
Test: Logging System

Verifies colored terminal output and all three log files are created.
Run from project root:  python tests/test_logger.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.logger import get_logger
from config import config

log = get_logger("test_logger")


def run():
    print("\n--- Logging System Test ---\n")

    log.debug("DEBUG  : this is a white debug message")
    log.info("INFO   : this is a green info message")
    log.warning("WARNING: this is a yellow warning message")
    log.error("ERROR  : this is a red error message")
    log.critical("CRITICAL: this is a bold-red critical message")

    # Test helper methods
    log.log_lead_found("Sharma Hair Accessories", "indiamart")
    log.log_progress(
        step="indiamart_scraping",
        status="IN_PROGRESS",
        details="Query 5 of 80 complete, 34 leads found so far"
    )

    # Give handlers a moment to flush
    time.sleep(0.1)

    # Verify files exist
    files = {
        "session.log":  config.SESSION_LOG_PATH,
        "errors.log":   config.ERROR_LOG_PATH,
        "progress.log": config.PROGRESS_LOG_PATH,
    }

    print("\n--- Log File Verification ---")
    all_ok = True
    for label, path in files.items():
        exists = path.exists()
        size   = path.stat().st_size if exists else 0
        status = "OK" if exists and size > 0 else "MISSING or EMPTY"
        print(f"  {label:<14} {status}  ({path})")
        if status != "OK":
            all_ok = False

    # Check errors.log does NOT contain DEBUG lines
    err_content = config.ERROR_LOG_PATH.read_text(encoding="utf-8")
    if "DEBUG" in err_content:
        print("\n  FAIL: errors.log should not contain DEBUG messages")
        all_ok = False

    # Check progress.log does NOT contain DEBUG lines
    prog_content = config.PROGRESS_LOG_PATH.read_text(encoding="utf-8")
    if "DEBUG" in prog_content:
        print("\n  FAIL: progress.log should not contain DEBUG messages")
        all_ok = False

    print()
    if all_ok:
        print("  ALL TESTS PASSED - Logging system working correctly")
    else:
        print("  SOME TESTS FAILED - Check output above")
        sys.exit(1)


if __name__ == "__main__":
    run()
