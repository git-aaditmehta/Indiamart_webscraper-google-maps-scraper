"""
DadLeadsAgent - Configuration Module

Loads and validates all environment variables on startup.
All constants and settings live here -- nothing is hardcoded elsewhere.

Usage:
    from config import config
    print(config.GOOGLE_MAPS_API_KEY)
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
_env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=_env_path)


def _require(var_name: str, where_to_find: str) -> str:
    """Read a required env var or exit with a clear message."""
    value = os.getenv(var_name)
    if not value:
        print(f"\nMISSING ENV VARIABLE: {var_name}")
        print(f"Where to find / set it: {where_to_find}")
        print(f"Open your .env file and add:  {var_name}=<value>\n")
        sys.exit(1)
    return value


def _optional(var_name: str, default: str) -> str:
    return os.getenv(var_name, default)


class Config:
    """Central config object. Import and use `config` (singleton below)."""

    def __init__(self):
        # -- Required variables --
        self.GOOGLE_MAPS_API_KEY: str = _require(
            "GOOGLE_PLACES_API_KEY",
            "Google Cloud Console -> APIs & Services -> Credentials -> your API key"
        )
        self.GOOGLE_SHEET_ID: str = _require(
            "GOOGLE_SHEET_ID",
            "Open the Google Sheet -> copy the long ID from the URL"
        )
        self.INDIAMART_PHONE: str = _require(
            "INDIAMART_PHONE",
            "Your IndiaMart-registered mobile number (no spaces, no +91)"
        )

        # -- Optional variables with sensible defaults --
        self.GOOGLE_CREDENTIALS_FILE: str = _optional(
            "GOOGLE_CREDENTIALS_FILE", "credentials.json"
        )
        self.GOOGLE_TOKEN_FILE: str = _optional(
            "GOOGLE_TOKEN_FILE", "token.json"
        )
        self.MIN_DELAY_SECONDS: float = float(
            _optional("MIN_DELAY_SECONDS", "3")
        )
        self.MAX_DELAY_SECONDS: float = float(
            _optional("MAX_DELAY_SECONDS", "7")
        )
        self.MAX_RETRIES: int = int(_optional("MAX_RETRIES", "3"))
        self.BATCH_SIZE: int = int(_optional("BATCH_SIZE", "50"))
        self.PROJECT_NAME: str = _optional("PROJECT_NAME", "DadLeadsAgent")
        self.LOG_LEVEL: str = _optional("LOG_LEVEL", "DEBUG")
        self.CHECKPOINT_FILE: str = _optional(
            "CHECKPOINT_FILE", "checkpoint.json"
        )
        self.PROGRESS_LOG: str = _optional("PROGRESS_LOG", "progress.log")
        self.ERROR_LOG: str = _optional("ERROR_LOG", "errors.log")
        self.BACKUP_CSV: str = _optional("BACKUP_CSV", "leads_backup.csv")

        # -- Derived paths --
        self.BASE_DIR: Path = Path(__file__).parent
        self.DATA_DIR: Path = self.BASE_DIR / "data"
        self.LOGS_DIR: Path = self.BASE_DIR / "logs"
        self.DOCS_DIR: Path = self.BASE_DIR / "docs"
        self.CHECKPOINT_PATH: Path = self.DATA_DIR / self.CHECKPOINT_FILE
        self.BACKUP_CSV_PATH: Path = self.DATA_DIR / self.BACKUP_CSV
        self.CREDENTIALS_PATH: Path = self.BASE_DIR / self.GOOGLE_CREDENTIALS_FILE
        self.TOKEN_PATH: Path = self.BASE_DIR / self.GOOGLE_TOKEN_FILE
        self.COOKIES_PATH: Path = self.BASE_DIR / "cookies.json"
        self.PROGRESS_LOG_PATH: Path = self.LOGS_DIR / self.PROGRESS_LOG
        self.ERROR_LOG_PATH: Path = self.LOGS_DIR / self.ERROR_LOG
        self.SESSION_LOG_PATH: Path = self.LOGS_DIR / "session.log"
        self.FAILED_LEADS_PATH: Path = self.DATA_DIR / "failed_leads.json"

    def validate(self) -> None:
        """Run at startup -- ensures directories exist and creds file is present."""
        for d in [self.DATA_DIR, self.LOGS_DIR, self.DOCS_DIR]:
            d.mkdir(parents=True, exist_ok=True)

        if not self.CREDENTIALS_PATH.exists():
            print(
                f"\nMISSING FILE: {self.CREDENTIALS_PATH}\n"
                "Download OAuth 2.0 credentials from:\n"
                "Google Cloud Console -> APIs & Services -> Credentials\n"
                "-> Create Credentials -> OAuth client ID -> Desktop app\n"
                "-> Download JSON -> rename to credentials.json\n"
                "-> Place in project root folder\n"
            )
            sys.exit(1)

    def summary(self) -> None:
        """Print a human-readable config summary."""
        sep = "=" * 48
        print(f"\n{sep}")
        print("  Config loaded successfully")
        print(sep)
        print(f"  Cities         : {len(CITIES)}")
        print(f"  Markets        : {len(MARKETS)}")
        print(f"  Product KWs    : {len(PRODUCT_KEYWORDS)}")
        print(f"  Negative KWs   : {len(NEGATIVE_KEYWORDS)}")
        print(f"  Search queries : {len(SEARCH_QUERIES)}")
        print(f"  Batch size     : {self.BATCH_SIZE}")
        print(f"  Delay range    : {self.MIN_DELAY_SECONDS}s - {self.MAX_DELAY_SECONDS}s")
        print(f"  Sheet ID       : {self.GOOGLE_SHEET_ID[:20]}...")
        print(f"{sep}\n")


# -- Singleton --
config = Config()


# -- Business constants (referenced across all modules) --

CITIES = [
    "Mumbai", "Delhi", "Surat", "Jaipur",
    "Bangalore", "Hyderabad", "Ahmedabad", "Kolkata",
    "Chennai", "Pune",
]

MARKETS = [
    "Crawford Market Mumbai",
    "Masjid Bunder Mumbai",
    "Bhuleshwar Mumbai",
    "Dadar Mumbai",
    "Sadar Bazaar Delhi",
    "Karol Bagh Delhi",
    "Chickpet Bangalore",
    "Begum Bazaar Hyderabad",
    "Johri Bazaar Jaipur",
    "Ratanpole Ahmedabad",
]

PRODUCT_KEYWORDS = [
    "hair clips", "hair rubber bands", "scrunchies",
    "kids hair accessories", "hair bands", "clutcher",
    "hair pins", "baby hair clips", "hair claw clips",
    "tic tac clips", "snap clips", "decorative hair bands",
    "fancy hair accessories", "imitation hair accessories",
    "bulk hair accessories", "ladies hair accessories",
]

NEGATIVE_KEYWORDS = [
    "wig", "wigs", "hair extension", "extensions",
    "salon", "saloon", "spa", "parlour", "parlor",
    "hair treatment", "hair transplant", "hair clinic",
    "human hair", "remy hair", "keratin", "rebonding",
    "luxury boutique", "designer only", "bridal studio",
]

SEARCH_QUERIES = [
    "hair clips wholesale",
    "hair rubber bands wholesale",
    "ladies hair accessories wholesale",
    "kids hair accessories wholesale",
    "scrunchies wholesale",
    "hair claw clips bulk supplier",
    "tic tac hair clips supplier",
    "hair pins wholesale",
    "hair bands wholesale",
    "imitation hair accessories supplier",
    "decorative hair accessories wholesale",
    "plastic hair clips manufacturer",
    "hair clutcher wholesale",
    "baby hair clips wholesale",
    "fancy hair accessories wholesale",
]

# Wholesale market keywords for scorer
WHOLESALE_MARKET_KEYWORDS = [
    "crawford market", "masjid bunder", "bhuleshwar", "dadar",
    "sadar bazaar", "karol bagh", "chickpet", "begum bazaar",
    "johri bazaar", "ratanpole", "wholesale market",
]


# Allow running directly as a smoke-test
if __name__ == "__main__":
    config.validate()
    config.summary()
