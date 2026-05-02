"""
DadLeadsAgent - CSV Backup Writer

Appends every lead to data/leads_backup.csv as a safety net.
Runs alongside the Sheets writer -- if Sheets fails, CSV never fails.

The CSV uses the same 18 columns as the Google Sheet plus a timestamp column.

Usage:
    from output.backup import CSVBackup
    backup = CSVBackup()
    backup.write_lead(lead_dict)
    backup.write_batch(leads_list)
    phones = backup.get_all_phones()
"""

import csv
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import config
from utils.logger import get_logger

log = get_logger(__name__)

# Same columns as the Google Sheet + a written_at timestamp
COLUMNS = [
    "business_name",
    "phone",
    "whatsapp",
    "city",
    "area_market",
    "full_address",
    "business_type",
    "products_sold",
    "source",
    "rating",
    "review_count",
    "website",
    "indiamart_url",
    "confidence_score",
    "lead_temperature",
    "date_added",
    "status",
    "notes",
    "written_at",
]


class CSVBackup:
    """
    Appends leads to a local CSV file.

    Always appends -- never overwrites.
    Creates the file with a header row if it does not exist.
    """

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path: Path = path or config.BACKUP_CSV_PATH
        self._ensure_file()

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def write_lead(self, lead: dict) -> None:
        """
        Append a single lead to the CSV.

        Args:
            lead: Lead dict. Unknown keys are ignored; missing keys become ''.
        """
        self.write_batch([lead])

    def write_batch(self, leads: list[dict]) -> int:
        """
        Append a list of leads to the CSV.

        Args:
            leads: List of lead dicts.

        Returns:
            Number of rows written.
        """
        if not leads:
            return 0
        try:
            with self.path.open("a", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(
                    fh,
                    fieldnames=COLUMNS,
                    extrasaction="ignore",
                )
                ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                for lead in leads:
                    row = {col: lead.get(col, "") for col in COLUMNS}
                    row["written_at"] = ts
                    writer.writerow(row)
            log.debug(f"CSV backup: {len(leads)} lead(s) appended to {self.path}")
            return len(leads)
        except OSError as exc:
            log.error(f"CSV backup write failed: {exc}")
            return 0

    def daily_backup(self) -> Optional[Path]:
        """
        Copy the current CSV to data/backup_YYYY_MM_DD.csv.

        Returns:
            Path to the daily backup file, or None on failure.
        """
        date_str = datetime.now().strftime("%Y_%m_%d")
        dest = self.path.parent / f"backup_{date_str}.csv"
        try:
            shutil.copy2(self.path, dest)
            log.info(f"Daily backup created: {dest}")
            return dest
        except OSError as exc:
            log.error(f"Daily backup failed: {exc}")
            return None

    def get_all_phones(self) -> set[str]:
        """
        Read all phone numbers from the CSV for deduplication.

        Useful as a fallback when the Google Sheet is unavailable.

        Returns:
            Set of normalised phone number strings (digits only, no +91).
        """
        phones: set[str] = set()
        if not self.path.exists():
            return phones
        try:
            with self.path.open(newline="", encoding="utf-8") as fh:
                reader = csv.DictReader(fh)
                for row in reader:
                    p = _clean_phone(str(row.get("phone", "")))
                    if p:
                        phones.add(p)
        except OSError as exc:
            log.error(f"Could not read CSV for phone lookup: {exc}")
        return phones

    def get_row_count(self) -> int:
        """
        Return the number of data rows in the CSV (excludes header).

        Returns:
            Integer row count.
        """
        if not self.path.exists():
            return 0
        try:
            with self.path.open(newline="", encoding="utf-8") as fh:
                reader = csv.reader(fh)
                # subtract 1 for the header row
                return max(0, sum(1 for _ in reader) - 1)
        except OSError:
            return 0

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _ensure_file(self) -> None:
        """Create the CSV with a header row if it does not already exist."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            try:
                with self.path.open("w", newline="", encoding="utf-8") as fh:
                    csv.DictWriter(fh, fieldnames=COLUMNS).writeheader()
                log.info(f"CSV backup file created: {self.path}")
            except OSError as exc:
                log.error(f"Could not create CSV backup file: {exc}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _clean_phone(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return digits
