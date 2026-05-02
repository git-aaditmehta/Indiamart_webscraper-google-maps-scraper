"""
DadLeadsAgent - Google Sheets Writer

Writes leads to the configured Google Sheet with:
  - Frozen + bold header row
  - Color-coded rows by lead temperature
  - Duplicate-safe writes (checks phone before inserting)
  - Batch writes (default 50 rows per API call)
  - Failed-write recovery via failed_writes.json

Column layout (A-R):
  A  Business Name       J  Rating
  B  Phone Number        K  Review Count
  C  WhatsApp            L  Website
  D  City                M  IndiaMart/Maps URL
  E  Area / Market       N  Confidence Score
  F  Full Address        O  Lead Temperature
  G  Business Type       P  Date Added
  H  Products Sold       Q  Status  (dad fills)
  I  Source              R  Notes   (dad fills)

Usage:
    from output.sheets import SheetsWriter
    writer = SheetsWriter()
    writer.setup_sheet()
    writer.write_batch(leads_list)
"""

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import gspread
from gspread.exceptions import APIError, SpreadsheetNotFound
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

from config import config
from utils.logger import get_logger

log = get_logger(__name__)

# Google API scopes needed
_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

SHEET_NAME = "Sheet1"

# Exact column headers — order matters, must match column letters A-R
HEADERS = [
    "Business Name",       # A
    "Phone Number",        # B
    "WhatsApp",            # C
    "City",                # D
    "Area / Market",       # E
    "Full Address",        # F
    "Business Type",       # G
    "Products Sold",       # H
    "Source",              # I
    "Rating",              # J
    "Review Count",        # K
    "Website",             # L
    "IndiaMart/Maps URL",  # M
    "Confidence Score",    # N
    "Lead Temperature",    # O
    "Date Added",          # P
    "Status",              # Q
    "Notes",               # R
]

# gspread background colors (RGB 0-1 floats)
_COLOR_GREEN  = {"red": 0.851, "green": 0.918, "blue": 0.827}  # HOT
_COLOR_YELLOW = {"red": 1.0,   "green": 0.949, "blue": 0.8}    # WARM
_COLOR_WHITE  = {"red": 1.0,   "green": 1.0,   "blue": 1.0}    # COLD
_COLOR_HEADER = {"red": 0.204, "green": 0.396, "blue": 0.643}  # header bg (dark blue)
_COLOR_HDR_FG = {"red": 1.0,   "green": 1.0,   "blue": 1.0}    # header text (white)

_TEMP_COLORS = {
    "HOT":  _COLOR_GREEN,
    "WARM": _COLOR_YELLOW,
    "COLD": _COLOR_WHITE,
    "SKIP": _COLOR_WHITE,
}

# Column index (0-based) of the phone number column
_PHONE_COL_IDX = 1  # B


class SheetsWriter:
    """
    Manages all Google Sheets interactions for the leads output.

    Call setup_sheet() once per session to ensure headers exist.
    Then use write_batch() to append leads.
    """

    def __init__(self) -> None:
        self._gc: Optional[gspread.Client] = None
        self._ws: Optional[gspread.Worksheet] = None
        self._existing_phones: set[str] = set()
        self._failed_writes_path: Path = config.DATA_DIR / "failed_writes.json"

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def authenticate(self) -> None:
        """
        Authenticate with Google APIs using OAuth2.

        First run: opens browser for user consent, saves token.json.
        Subsequent runs: loads token.json silently.
        If token expired: refreshes automatically.

        Raises:
            SystemExit: if credentials.json is missing.
        """
        creds = None

        if config.TOKEN_PATH.exists():
            try:
                creds = Credentials.from_authorized_user_file(
                    str(config.TOKEN_PATH), _SCOPES
                )
            except Exception as exc:
                log.warning(f"Could not load token.json: {exc}  -- will re-authenticate")
                creds = None

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                log.info("Token expired -- refreshing automatically...")
                try:
                    creds.refresh(Request())
                    log.info("Token refreshed successfully.")
                except Exception as exc:
                    log.warning(f"Token refresh failed: {exc}  -- re-authenticating")
                    creds = None

            if not creds:
                log.info("Opening browser for Google authentication...")
                print("\n" + "=" * 56)
                print("  GOOGLE AUTHENTICATION REQUIRED")
                print("  A browser window will open.")
                print("  Sign in with your Google account and allow access.")
                print("=" * 56 + "\n")
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(config.CREDENTIALS_PATH), _SCOPES
                )
                creds = flow.run_local_server(port=0)

            config.TOKEN_PATH.write_text(
                creds.to_json(), encoding="utf-8"
            )
            log.info(f"Token saved to {config.TOKEN_PATH}")

        self._gc = gspread.authorize(creds)
        log.info("Google Sheets authenticated successfully.")

    # ------------------------------------------------------------------
    # Sheet setup
    # ------------------------------------------------------------------

    def setup_sheet(self) -> None:
        """
        Connect to the sheet and ensure headers are present.

        Creates the header row if missing, freezes it, bolds it, and
        color-codes the header background. Also loads existing phone
        numbers for duplicate checking.

        Raises:
            SystemExit: if the sheet cannot be opened.
        """
        if not self._gc:
            self.authenticate()

        try:
            spreadsheet = self._gc.open_by_key(config.GOOGLE_SHEET_ID)
            self._ws = spreadsheet.worksheet(SHEET_NAME)
            log.info(f"Connected to sheet: '{SHEET_NAME}'")
        except SpreadsheetNotFound:
            log.error(
                f"Spreadsheet not found: {config.GOOGLE_SHEET_ID}\n"
                "Check GOOGLE_SHEET_ID in your .env file."
            )
            raise
        except Exception as exc:
            log.error(f"Could not open sheet: {exc}")
            raise

        # Write headers if row 1 is empty
        first_row = self._ws.row_values(1)
        if not first_row or first_row[0] != "Business Name":
            log.info("Writing headers to sheet...")
            self._ws.update("A1", [HEADERS])
            self._format_header_row()
            log.info("Headers written and formatted.")
        else:
            log.info("Headers already present -- skipping header write.")

        # Freeze header row
        try:
            self._ws.freeze(rows=1)
        except Exception as exc:
            log.warning(f"Could not freeze header row: {exc}")

        # Load existing phones for dedup
        self._existing_phones = self._load_existing_phones()
        log.info(f"Loaded {len(self._existing_phones)} existing phone numbers from sheet.")

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def write_lead(self, lead: dict) -> bool:
        """
        Write a single lead to the sheet (checks for duplicates first).

        Args:
            lead: Lead dict matching the HEADERS column layout.

        Returns:
            True if written, False if skipped (duplicate or error).
        """
        return len(self.write_batch([lead])) > 0

    def write_batch(self, leads: list[dict]) -> list[dict]:
        """
        Write a list of leads to the sheet in one API call.

        Skips leads whose phone number already exists in the sheet.
        On API failure saves to failed_writes.json for retry.

        Args:
            leads: List of lead dicts.

        Returns:
            List of leads that were successfully written.
        """
        if not self._ws:
            log.error("Sheet not set up -- call setup_sheet() first.")
            return []

        rows_to_write: list[list] = []
        written_leads: list[dict] = []

        for lead in leads:
            phone = _clean_phone(str(lead.get("phone", "")))
            if phone and phone in self._existing_phones:
                log.debug(
                    f"Sheet duplicate skipped: '{lead.get('business_name')}' "
                    f"(phone {phone} already in sheet)"
                )
                continue
            rows_to_write.append(_lead_to_row(lead))
            written_leads.append(lead)
            if phone:
                self._existing_phones.add(phone)

        if not rows_to_write:
            log.info("No new leads to write (all duplicates).")
            return []

        try:
            self._ws.append_rows(rows_to_write, value_input_option="USER_ENTERED")
            log.info(f"Wrote {len(rows_to_write)} leads to sheet.")

            # Color-code each written row
            self._colorize_new_rows(written_leads, len(rows_to_write))

            return written_leads

        except APIError as exc:
            log.error(f"Sheets API error while writing: {exc}")
            self._save_failed_writes(leads)
            return []
        except Exception as exc:
            log.error(f"Unexpected error writing to sheet: {exc}")
            self._save_failed_writes(leads)
            return []

    def retry_failed_writes(self) -> int:
        """
        Attempt to write any leads that previously failed.

        Returns:
            Number of leads successfully written on retry.
        """
        if not self._failed_writes_path.exists():
            return 0

        try:
            failed = json.loads(
                self._failed_writes_path.read_text(encoding="utf-8")
            )
        except (json.JSONDecodeError, OSError):
            return 0

        if not failed:
            return 0

        log.info(f"Retrying {len(failed)} previously failed lead writes...")
        written = self.write_batch(failed)
        if written:
            # Remove successfully retried leads from the file
            remaining = [l for l in failed if l not in written]
            if remaining:
                self._failed_writes_path.write_text(
                    json.dumps(remaining, indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
            else:
                self._failed_writes_path.unlink()
            log.info(f"Retry: {len(written)} leads written, {len(remaining)} still pending.")
        return len(written)

    # ------------------------------------------------------------------
    # Query helpers
    # ------------------------------------------------------------------

    def lead_exists(self, phone: str) -> bool:
        """
        Check if a phone number already exists in the sheet.

        Args:
            phone: Phone number string (any format).

        Returns:
            True if the phone is already in the sheet.
        """
        return _clean_phone(phone) in self._existing_phones

    def get_existing_phones(self) -> set[str]:
        """Return the cached set of phone numbers already in the sheet."""
        return set(self._existing_phones)

    def get_total_count(self) -> int:
        """
        Return the total number of data rows in the sheet (excludes header).

        Returns:
            Row count as integer.
        """
        if not self._ws:
            return 0
        try:
            return max(0, self._ws.row_count - 1)
        except Exception:
            all_values = self._ws.get_all_values()
            return max(0, len(all_values) - 1)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _load_existing_phones(self) -> set[str]:
        """Read column B (phone) from all data rows and return as a set."""
        try:
            phones_raw = self._ws.col_values(_PHONE_COL_IDX + 1)  # gspread is 1-based
            # Skip header
            return {
                _clean_phone(p)
                for p in phones_raw[1:]
                if p and _clean_phone(p)
            }
        except Exception as exc:
            log.warning(f"Could not load existing phones from sheet: {exc}")
            return set()

    def _format_header_row(self) -> None:
        """Bold and color-code the header row."""
        try:
            last_col = chr(ord("A") + len(HEADERS) - 1)
            self._ws.format(
                f"A1:{last_col}1",
                {
                    "textFormat": {"bold": True, "foregroundColor": _COLOR_HDR_FG},
                    "backgroundColor": _COLOR_HEADER,
                    "horizontalAlignment": "CENTER",
                },
            )
        except Exception as exc:
            log.warning(f"Could not format header row: {exc}")

    def _colorize_new_rows(self, leads: list[dict], count: int) -> None:
        """Color the rows that were just appended based on lead temperature."""
        try:
            all_vals = self._ws.get_all_values()
            total_rows = len(all_vals)
            start_row = total_rows - count + 1  # 1-based

            for i, lead in enumerate(leads):
                row_num = start_row + i
                temp = str(lead.get("lead_temperature", "COLD")).upper()
                color = _TEMP_COLORS.get(temp, _COLOR_WHITE)
                last_col = chr(ord("A") + len(HEADERS) - 1)
                self._ws.format(
                    f"A{row_num}:{last_col}{row_num}",
                    {"backgroundColor": color},
                )
                time.sleep(0.05)  # avoid format request rate limit
        except Exception as exc:
            log.warning(f"Could not color rows: {exc}")

    def _save_failed_writes(self, leads: list[dict]) -> None:
        """Append leads to failed_writes.json for later retry."""
        existing: list[dict] = []
        if self._failed_writes_path.exists():
            try:
                existing = json.loads(
                    self._failed_writes_path.read_text(encoding="utf-8")
                )
            except (json.JSONDecodeError, OSError):
                pass
        existing.extend(leads)
        self._failed_writes_path.write_text(
            json.dumps(existing, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        log.warning(
            f"Saved {len(leads)} failed leads to {self._failed_writes_path}"
        )


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _lead_to_row(lead: dict) -> list:
    """Convert a lead dict to a flat list matching the HEADERS column order."""
    return [
        str(lead.get("business_name", "")),
        str(lead.get("phone", "")),
        str(lead.get("whatsapp", lead.get("phone", ""))),
        str(lead.get("city", "")),
        str(lead.get("area_market", "")),
        str(lead.get("full_address", "")),
        str(lead.get("business_type", "")),
        str(lead.get("products_sold", "")),
        str(lead.get("source", "")),
        str(lead.get("rating", "")),
        str(lead.get("review_count", "")),
        str(lead.get("website", "")),
        str(lead.get("indiamart_url", lead.get("maps_url", ""))),
        str(lead.get("confidence_score", "")),
        str(lead.get("lead_temperature", "")),
        str(lead.get("date_added", datetime.now().strftime("%Y-%m-%d"))),
        "",  # Status -- dad fills
        "",  # Notes  -- dad fills
    ]


def _clean_phone(phone: str) -> str:
    """Digits only; strip leading 91 country code if present."""
    digits = "".join(ch for ch in str(phone) if ch.isdigit())
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return digits
