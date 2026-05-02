"""
DadLeadsAgent - Main Orchestrator

Connects every module into a single pipeline:
  1. Config + logging
  2. Checkpoint (resume if crashed)
  3. Google Sheets connection
  4. Deduplication setup
  5. Phase 1: IndiaMart scraping
  6. Phase 2: Google Maps scraping
  7. Final summary

Usage:
    python main.py                 # run full pipeline
    python main.py --maps-only     # skip IndiaMart
    python main.py --indiamart-only
    python main.py --reset         # start fresh (delete checkpoint)
    python main.py --test          # 3 queries each, test sheet tab
"""

import argparse
import signal
import sys
import time
import uuid
from datetime import datetime

from config import config, CITIES, MARKETS
from utils.logger import get_logger
from utils.checkpoint import Checkpoint
from utils.queries import QueryGenerator
from processors.filter import rule_filter
from processors.scorer import score_lead
from processors.deduplicator import Deduplicator
from output.sheets import SheetsWriter
from output.backup import CSVBackup
from scrapers.google_maps import GoogleMapsScraper
from scrapers.indiamart import IndiaMartScraper

log = get_logger(__name__)


# ---------------------------------------------------------------------------
# Graceful shutdown on Ctrl+C
# ---------------------------------------------------------------------------

_shutdown_requested = False

def _handle_sigint(sig, frame):
    global _shutdown_requested
    _shutdown_requested = True
    print("\n\n  Ctrl+C received -- finishing current batch then stopping...")

signal.signal(signal.SIGINT, _handle_sigint)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    args = _parse_args()

    # 1. Validate config
    config.validate()
    log.info("Config validated.")

    # 2. Reset if requested
    cp = Checkpoint()
    if args.reset:
        cp.reset_checkpoint()
        print("  Checkpoint reset. Starting fresh.\n")

    # 3. Load or create checkpoint
    data = cp.load_or_create()
    cp.set_step("startup")

    # 4. Generate queries
    qg = QueryGenerator()
    if args.test:
        indiamart_queries = qg.priority_queries()[:3]
        maps_queries      = qg.google_maps_queries()[:3]
    else:
        indiamart_queries = qg.indiamart_queries()
        maps_queries      = qg.google_maps_queries()

    cp.save_checkpoint({"queries_total": len(indiamart_queries) + len(maps_queries)})

    # 5. Connect to Google Sheets
    sheet_writer = SheetsWriter()
    try:
        sheet_writer.setup_sheet()
        existing_phones = sheet_writer.get_existing_phones()
        log.info(f"Sheets ready. Existing leads: {sheet_writer.get_total_count()}")
    except Exception as exc:
        log.error(f"Could not connect to Google Sheets: {exc}")
        print("  WARNING: Sheets unavailable. Running CSV-only mode.")
        existing_phones = set()

    # 6. CSV backup (always on)
    csv_backup = CSVBackup()
    existing_phones |= csv_backup.get_all_phones()

    # 7. Deduplicator
    dedup = Deduplicator()
    dedup.load_existing([{"phone": p} for p in existing_phones])

    # 8. Print session banner
    sep = "=" * 48
    print(f"\n{sep}")
    print("  DAD LEADS AGENT - SESSION START")
    print(sep)
    print(f"  Session ID  : {data.get('session_id', '?')[:16]}...")
    print(f"  Mode        : {'TEST (3 queries)' if args.test else 'FULL RUN'}")
    print(f"  IndiaMart Q : {len(indiamart_queries)}")
    print(f"  Maps Q      : {len(maps_queries)}")
    print(f"  Leads so far: {data.get('leads_found', 0)}")
    print(f"  Dedup pool  : {len(existing_phones)} phones loaded")
    print(sep + "\n")

    # Collect all leads across phases
    session_leads: list[dict] = []
    batch: list[dict] = []

    def flush_batch():
        """
        Write accumulated leads to Sheets + CSV, then clear batch.
        ALL leads go to CSV. Only leads with a phone number go to Sheet.
        """
        nonlocal batch
        if not batch:
            return
        unique = dedup.deduplicate_batch(batch)
        if unique:
            # CSV gets every lead regardless of phone
            csv_backup.write_batch(unique)

            # Sheet only gets leads where phone was captured
            with_phone = [l for l in unique if l.get("phone", "").strip()]
            written = sheet_writer.write_batch(with_phone) if with_phone else []

            cp.increment_leads(
                written=len(written),
                deduped=len(batch) - len(unique),
            )
            log.info(
                f"Flushed {len(unique)} leads "
                f"({len(with_phone)} with phone -> Sheet, "
                f"{len(unique)} -> CSV)."
            )
        batch = []

    def add_leads(leads: list[dict]):
        nonlocal batch, session_leads
        session_leads.extend(leads)
        batch.extend(leads)
        cp.increment_leads(found=len(leads))
        if len(batch) >= config.BATCH_SIZE:
            flush_batch()

    # ------------------------------------------------------------------
    # Phase 1: IndiaMart
    # ------------------------------------------------------------------
    if not args.maps_only:
        cp.set_step("indiamart_scraping", "indiamart")
        log.log_progress("IndiaMart Scraping", "START",
                         f"{len(indiamart_queries)} queries")

        indiamart = IndiaMartScraper()
        try:
            if not indiamart.login():
                log.error("IndiaMart login failed. Skipping IndiaMart phase.")
            else:
                for i, query in enumerate(indiamart_queries):
                    if _shutdown_requested:
                        break
                    if cp.is_query_done(f"im:{query}"):
                        log.debug(f"[IM] Skip (done): {query}")
                        continue

                    log.info(f"[IM] Query {i+1}/{len(indiamart_queries)}: {query}")
                    cp.update_query_index(i)

                    try:
                        leads = indiamart.scrape_query(
                            query,
                            max_pages=1 if args.test else 3,
                        )
                        add_leads(leads)
                        cp.mark_query_complete(f"im:{query}")
                        if (i + 1) % 10 == 0:
                            flush_batch()
                    except Exception as exc:
                        log.error(f"[IM] Query failed '{query}': {exc}")
                        cp.mark_query_failed(f"im:{query}", str(exc))

                    _human_sleep(config.MIN_DELAY_SECONDS, config.MAX_DELAY_SECONDS)

        finally:
            indiamart.close()
            flush_batch()

        log.log_progress("IndiaMart Scraping", "COMPLETE",
                         f"{cp.data.get('leads_found', 0)} leads so far")

    # ------------------------------------------------------------------
    # Phase 2: Google Maps
    # ------------------------------------------------------------------
    if not args.indiamart_only:
        cp.set_step("maps_scraping", "google_maps")
        log.log_progress("Google Maps Scraping", "START",
                         f"{len(maps_queries)} queries")

        maps = GoogleMapsScraper()
        for i, query in enumerate(maps_queries):
            if _shutdown_requested:
                break
            if cp.is_query_done(f"gm:{query}"):
                log.debug(f"[GM] Skip (done): {query}")
                continue

            log.info(f"[GM] Query {i+1}/{len(maps_queries)}: {query}")
            cp.update_query_index(i)

            try:
                leads = maps.scrape_query(query)
                add_leads(leads)
                cp.mark_query_complete(f"gm:{query}")
                if (i + 1) % 10 == 0:
                    flush_batch()
            except Exception as exc:
                log.error(f"[GM] Query failed '{query}': {exc}")
                cp.mark_query_failed(f"gm:{query}", str(exc))

            time.sleep(0.1)  # Maps API rate limit

        flush_batch()
        log.log_progress("Google Maps Scraping", "COMPLETE",
                         f"{cp.data.get('leads_found', 0)} total leads")

    # ------------------------------------------------------------------
    # Final summary
    # ------------------------------------------------------------------
    cp.set_step("complete")
    cp.save_checkpoint({"status": "complete"})
    dedup_stats = dedup.get_duplicate_stats()

    print(f"\n{sep}")
    print("  SESSION COMPLETE")
    print(sep)
    print(f"  Leads found       : {cp.data.get('leads_found', 0)}")
    print(f"  Written to sheet  : {cp.data.get('leads_written_to_sheets', 0)}")
    print(f"  Filtered out      : {cp.data.get('leads_filtered_out', 0)}")
    print(f"  Duplicates removed: {dedup_stats.get('total_checked', 0) - dedup_stats.get('unique_kept', 0)}")
    print(f"  Queries completed : {cp.data.get('queries_completed', 0)}")
    print(f"  Queries failed    : {cp.data.get('queries_failed', 0)}")
    print(f"  Sheet URL         : https://docs.google.com/spreadsheets/d/{config.GOOGLE_SHEET_ID}")
    print(sep + "\n")

    if _shutdown_requested:
        print("  Agent paused by user. Run again to resume.\n")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="DadLeadsAgent")
    p.add_argument("--reset",          action="store_true", help="Delete checkpoint, start fresh")
    p.add_argument("--test",           action="store_true", help="3 queries only (for testing)")
    p.add_argument("--maps-only",      action="store_true", help="Skip IndiaMart")
    p.add_argument("--indiamart-only", action="store_true", help="Skip Google Maps")
    return p.parse_args()


def _human_sleep(min_s: float, max_s: float) -> None:
    import random
    time.sleep(random.uniform(min_s, max_s))


if __name__ == "__main__":
    main()
