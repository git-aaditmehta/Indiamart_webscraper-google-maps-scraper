"""
DadLeadsAgent - Checkpoint System

Saves and restores scraping progress so the agent can resume after
any crash, interruption, or network failure without re-scraping
already-completed queries.

Checkpoint file location: data/checkpoint.json  (set via config)

Usage:
    from utils.checkpoint import Checkpoint
    cp = Checkpoint()
    cp.create_checkpoint()          # start fresh
    cp.mark_query_complete(query)   # after each query
    resume_idx = cp.get_resume_point()
"""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from config import config
from utils.logger import get_logger

log = get_logger(__name__)

_TS_FMT = "%Y-%m-%d %H:%M:%S"


def _now() -> str:
    return datetime.now().strftime(_TS_FMT)


class Checkpoint:
    """
    Manages a single JSON checkpoint file.

    The checkpoint tracks every query attempted so the agent can skip
    already-completed ones after a restart.

    Attributes:
        path: Absolute path to checkpoint.json.
        data: In-memory copy of the checkpoint dict.
    """

    def __init__(self, path: Path | None = None) -> None:
        self.path: Path = path or config.CHECKPOINT_PATH
        self.data: dict[str, Any] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create_checkpoint(self) -> dict[str, Any]:
        """
        Start a brand-new session, overwriting any existing checkpoint.

        Returns:
            The freshly created checkpoint dict.
        """
        self.data = {
            "session_id": str(uuid.uuid4()),
            "started_at": _now(),
            "last_updated": _now(),
            "current_step": "starting",
            "current_source": "",
            "queries_total": 0,
            "queries_completed": 0,
            "queries_failed": 0,
            "current_query_index": 0,
            "leads_found": 0,
            "leads_written_to_sheets": 0,
            "leads_filtered_out": 0,
            "leads_deduplicated": 0,
            "failed_queries": [],
            "completed_queries": [],
            "status": "running",
        }
        self._write()
        log.info(f"New checkpoint created  (session: {self.data['session_id']})")
        return self.data

    def save_checkpoint(self, updates: dict[str, Any] | None = None) -> None:
        """
        Persist in-memory data (plus any updates) to disk.

        Args:
            updates: Optional dict of fields to merge before saving.
        """
        if updates:
            self.data.update(updates)
        self.data["last_updated"] = _now()
        self._write()

    def load_checkpoint(self) -> dict[str, Any] | None:
        """
        Load an existing checkpoint from disk.

        Returns:
            Checkpoint dict if file exists, None otherwise.
        """
        if not self.path.exists():
            log.debug("No existing checkpoint found.")
            return None
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
            log.info(
                f"Checkpoint loaded  "
                f"(session: {self.data.get('session_id', '?')}, "
                f"completed queries: {self.data.get('queries_completed', 0)})"
            )
            return self.data
        except (json.JSONDecodeError, OSError) as exc:
            log.error(f"Failed to load checkpoint: {exc}")
            return None

    def load_or_create(self) -> dict[str, Any]:
        """
        Load existing checkpoint or create a new one if none exists.

        Returns:
            The active checkpoint dict.
        """
        existing = self.load_checkpoint()
        return existing if existing is not None else self.create_checkpoint()

    def mark_query_complete(self, query: str) -> None:
        """
        Record that a query has been fully scraped.

        Args:
            query: The search query string.
        """
        if query not in self.data.get("completed_queries", []):
            self.data.setdefault("completed_queries", []).append(query)
            self.data["queries_completed"] = len(self.data["completed_queries"])
        self.save_checkpoint()
        log.debug(f"Query marked complete: '{query}'")

    def mark_query_failed(self, query: str, error: str) -> None:
        """
        Record a query that could not be scraped.

        Args:
            query: The search query string.
            error: Short description of the failure reason.
        """
        entry = {"query": query, "error": error, "time": _now()}
        failed = self.data.setdefault("failed_queries", [])
        if not any(f["query"] == query for f in failed):
            failed.append(entry)
            self.data["queries_failed"] = len(failed)
        self.save_checkpoint()
        log.warning(f"Query marked failed: '{query}'  reason: {error}")

    def is_query_done(self, query: str) -> bool:
        """
        Check whether a query has already been completed.

        Args:
            query: The search query string.

        Returns:
            True if query is in completed_queries, False otherwise.
        """
        return query in self.data.get("completed_queries", [])

    def get_resume_point(self) -> int:
        """
        Return the index of the next query that needs to be scraped.

        Returns:
            Integer index (0-based) into the full query list.
        """
        return self.data.get("current_query_index", 0)

    def update_query_index(self, index: int) -> None:
        """
        Set the current query index so the agent knows where it is.

        Args:
            index: Current 0-based position in the query list.
        """
        self.save_checkpoint({"current_query_index": index})

    def increment_leads(
        self,
        found: int = 0,
        written: int = 0,
        filtered: int = 0,
        deduped: int = 0,
    ) -> None:
        """
        Add to the running lead counters.

        Args:
            found:    Leads discovered in this batch.
            written:  Leads successfully written to Sheets.
            filtered: Leads rejected by the keyword filter.
            deduped:  Leads removed as duplicates.
        """
        self.data["leads_found"] = self.data.get("leads_found", 0) + found
        self.data["leads_written_to_sheets"] = (
            self.data.get("leads_written_to_sheets", 0) + written
        )
        self.data["leads_filtered_out"] = (
            self.data.get("leads_filtered_out", 0) + filtered
        )
        self.data["leads_deduplicated"] = (
            self.data.get("leads_deduplicated", 0) + deduped
        )
        self.save_checkpoint()

    def set_step(self, step: str, source: str = "") -> None:
        """
        Update which pipeline step is currently running.

        Args:
            step:   Human-readable step name.
            source: Optional scraper source ('indiamart' / 'google_maps').
        """
        self.save_checkpoint({"current_step": step, "current_source": source})

    def reset_checkpoint(self) -> None:
        """Delete the checkpoint file and reset in-memory state."""
        if self.path.exists():
            self.path.unlink()
        self.data = {}
        log.info("Checkpoint reset -- starting fresh next run.")

    def summary(self) -> dict[str, Any]:
        """Return a copy of the current checkpoint data for display."""
        return dict(self.data)

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
