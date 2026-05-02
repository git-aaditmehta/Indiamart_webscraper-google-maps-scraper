"""
DadLeadsAgent - Deduplicator

Three-layer deduplication to prevent the same business appearing twice
in the output sheet, even if discovered via different scrapers or queries.

Layer 1: Exact phone match       -- fastest, catches obvious re-scrapes
Layer 2: Fuzzy name + same city  -- catches slight name variations
Layer 3: Address similarity      -- catches same address, different name

Usage:
    from processors.deduplicator import Deduplicator
    dedup = Deduplicator()
    dedup.load_existing(existing_leads_list)
    clean = dedup.deduplicate_batch(new_leads)
"""

from rapidfuzz import fuzz

from utils.logger import get_logger

log = get_logger(__name__)

_NAME_SIMILARITY_THRESHOLD    = 85   # % -- fuzzy name match
_ADDRESS_SIMILARITY_THRESHOLD = 90   # % -- address match


class Deduplicator:
    """
    Maintains a seen-set and deduplicates incoming leads against it.

    After processing a batch call deduplicate_batch(), stats are available
    via get_duplicate_stats().
    """

    def __init__(self) -> None:
        self._seen_phones: set[str]  = set()
        self._seen_leads: list[dict] = []
        self._stats = {
            "total_checked": 0,
            "duplicates_by_phone": 0,
            "duplicates_by_name": 0,
            "duplicates_by_address": 0,
            "unique_kept": 0,
        }

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def load_existing(self, existing_leads: list[dict]) -> None:
        """
        Pre-load existing leads (e.g. already written to Sheets / CSV)
        so new leads are checked against them.

        Args:
            existing_leads: List of lead dicts already in the output.
        """
        for lead in existing_leads:
            phone = _clean_phone(lead.get("phone", ""))
            if phone:
                self._seen_phones.add(phone)
            self._seen_leads.append(lead)
        log.info(f"Deduplicator loaded {len(existing_leads)} existing leads")

    def is_duplicate(self, new_lead: dict) -> bool:
        """
        Check whether new_lead already exists in seen leads.

        Args:
            new_lead: Incoming lead dict.

        Returns:
            True if duplicate, False if new.
        """
        phone = _clean_phone(new_lead.get("phone", ""))
        name  = str(new_lead.get("business_name", "")).strip().lower()
        city  = str(new_lead.get("city", "")).strip().lower()
        addr  = str(new_lead.get("full_address", "")).strip().lower()

        # Layer 1: exact phone
        if phone and phone in self._seen_phones:
            log.info(
                f"DUPLICATE (phone): '{new_lead.get('business_name')}' "
                f"-- phone {phone} already seen"
            )
            self._stats["duplicates_by_phone"] += 1
            return True

        # Layers 2 & 3: compare against all seen leads
        for seen in self._seen_leads:
            seen_name = str(seen.get("business_name", "")).strip().lower()
            seen_city = str(seen.get("city", "")).strip().lower()
            seen_addr = str(seen.get("full_address", "")).strip().lower()

            # Layer 2: fuzzy name + same city
            if name and seen_name and city == seen_city:
                name_sim = fuzz.ratio(name, seen_name)
                if name_sim >= _NAME_SIMILARITY_THRESHOLD:
                    log.info(
                        f"DUPLICATE (name): '{new_lead.get('business_name')}' "
                        f"matches '{seen.get('business_name')}' "
                        f"({name_sim:.0f}% similar) -- SKIPPED"
                    )
                    self._stats["duplicates_by_name"] += 1
                    return True

            # Layer 3: address similarity (partial_ratio handles length differences)
            if addr and seen_addr and len(addr) > 10:
                addr_sim = fuzz.partial_ratio(addr, seen_addr)
                if addr_sim >= _ADDRESS_SIMILARITY_THRESHOLD:
                    log.info(
                        f"DUPLICATE (address): '{new_lead.get('business_name')}' "
                        f"matches '{seen.get('business_name')}' "
                        f"({addr_sim:.0f}% address match) -- SKIPPED"
                    )
                    self._stats["duplicates_by_address"] += 1
                    return True

        return False

    def deduplicate_batch(self, leads: list[dict]) -> list[dict]:
        """
        Remove duplicates from a list of incoming leads, updating the
        seen-set with each unique lead so within-batch duplicates are
        also caught.

        Args:
            leads: List of incoming lead dicts.

        Returns:
            Deduplicated list (unique leads only).
        """
        unique: list[dict] = []
        for lead in leads:
            self._stats["total_checked"] += 1
            if self.is_duplicate(lead):
                continue
            # Accept this lead and add to seen-set
            unique.append(lead)
            self._stats["unique_kept"] += 1
            phone = _clean_phone(lead.get("phone", ""))
            if phone:
                self._seen_phones.add(phone)
            self._seen_leads.append(lead)

        log.info(
            f"Dedup batch: {len(leads)} in -> {len(unique)} unique "
            f"({len(leads) - len(unique)} removed)"
        )
        return unique

    def get_duplicate_stats(self) -> dict:
        """
        Return running duplicate statistics.

        Returns:
            Dict with keys: total_checked, duplicates_by_phone,
            duplicates_by_name, duplicates_by_address, unique_kept.
        """
        return dict(self._stats)

    def reset(self) -> None:
        """Clear all seen data (use between independent sessions)."""
        self._seen_phones.clear()
        self._seen_leads.clear()
        self._stats = {k: 0 for k in self._stats}


# ------------------------------------------------------------------
# Private helpers
# ------------------------------------------------------------------

def _clean_phone(phone: str) -> str:
    """Normalise phone: digits only, strip leading country code."""
    digits = "".join(ch for ch in str(phone) if ch.isdigit())
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return digits
