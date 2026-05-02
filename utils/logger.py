"""
DadLeadsAgent - Logging Module

Sets up colored terminal output + three rotating log files:
  - logs/session.log   : everything (DEBUG+)
  - logs/errors.log    : errors and critical only
  - logs/progress.log  : info and above (human-readable progress)

Usage:
    from utils.logger import get_logger
    log = get_logger(__name__)
    log.info("Found lead: Sharma Traders")
    log.log_lead_found("Sharma Traders", "indiamart")
    log.log_progress("indiamart_scraping", "IN_PROGRESS", "Query 5/80 complete")
"""

import logging
import sys
from datetime import datetime
from pathlib import Path

import colorlog

from config import config


# ---------------------------------------------------------------------------
# File handler factory
# ---------------------------------------------------------------------------

def _file_handler(path: Path, level: int, fmt: str) -> logging.FileHandler:
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter(fmt))
    return handler


# ---------------------------------------------------------------------------
# One-time root logger setup (called on first import)
# ---------------------------------------------------------------------------

_FORMAT_FILE = "[%(asctime)s] [%(levelname)-8s] [%(name)s] %(message)s"
_DATE_FMT = "%Y-%m-%d %H:%M:%S"

_COLOR_FORMAT = (
    "%(log_color)s[%(asctime)s] [%(levelname)-8s]%(reset)s "
    "%(blue)s[%(name)s]%(reset)s %(message)s"
)

_LOG_COLORS = {
    "DEBUG":    "white",
    "INFO":     "green",
    "WARNING":  "yellow",
    "ERROR":    "red",
    "CRITICAL": "bold_red",
}

_root_configured = False


def _configure_root() -> None:
    global _root_configured
    if _root_configured:
        return
    _root_configured = True

    root = logging.getLogger()
    level = getattr(logging, config.LOG_LEVEL.upper(), logging.DEBUG)
    root.setLevel(level)

    # -- Terminal (colored) --
    console = colorlog.StreamHandler(sys.stdout)
    console.setLevel(level)
    console.setFormatter(
        colorlog.ColoredFormatter(
            _COLOR_FORMAT,
            datefmt=_DATE_FMT,
            log_colors=_LOG_COLORS,
            reset=True,
        )
    )
    root.addHandler(console)

    # -- session.log : everything --
    root.addHandler(
        _file_handler(config.SESSION_LOG_PATH, logging.DEBUG, _FORMAT_FILE)
    )

    # -- errors.log : ERROR + CRITICAL only --
    root.addHandler(
        _file_handler(config.ERROR_LOG_PATH, logging.ERROR, _FORMAT_FILE)
    )

    # -- progress.log : INFO + above --
    root.addHandler(
        _file_handler(config.PROGRESS_LOG_PATH, logging.INFO, _FORMAT_FILE)
    )


# ---------------------------------------------------------------------------
# Extended logger with helper methods
# ---------------------------------------------------------------------------

class AgentLogger(logging.Logger):
    """Standard logger + two domain-specific helpers."""

    def log_progress(self, step: str, status: str, details: str = "") -> None:
        """
        Write a structured progress block to progress.log and terminal.

        Args:
            step:    Name of the current pipeline step.
            status:  Short status string (IN_PROGRESS, COMPLETE, FAILED, etc.)
            details: Any extra context.
        """
        sep = "=" * 32
        timestamp = datetime.now().strftime(_DATE_FMT)
        block = (
            f"\n{sep}\n"
            f"STEP: {step}\n"
            f"STATUS: {status}\n"
            f"TIME: {timestamp}\n"
            f"DETAILS: {details}\n"
            f"{sep}"
        )
        self.info(block)

    def log_lead_found(self, business_name: str, source: str) -> None:
        """
        Log a newly discovered lead at INFO level so it stands out.

        Args:
            business_name: Name of the business.
            source:        Data source ('indiamart' or 'google_maps').
        """
        self.info(f"[LEAD FOUND] {business_name}  (source: {source})")


# ---------------------------------------------------------------------------
# Public factory
# ---------------------------------------------------------------------------

def get_logger(name: str) -> AgentLogger:
    """
    Return an AgentLogger for the given module name.

    Args:
        name: Typically __name__ of the calling module.

    Returns:
        Configured AgentLogger instance.
    """
    _configure_root()
    logging.setLoggerClass(AgentLogger)
    logger = logging.getLogger(name)
    # If root already set up the class swap, existing loggers need re-wrapping.
    if not isinstance(logger, AgentLogger):
        logger.__class__ = AgentLogger
    return logger  # type: ignore[return-value]
