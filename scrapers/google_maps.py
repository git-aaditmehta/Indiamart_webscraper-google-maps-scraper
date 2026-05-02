"""
DadLeadsAgent - Google Maps Places API Scraper

Uses the Google Places API (Text Search + Place Details) to find
wholesale hair accessories businesses across Indian cities.

Flow per query:
  1. Text Search  -> list of place_ids
  2. Place Details -> phone, address, rating, website, etc.
  3. rule_filter() -> discard salons/wigs/etc.
  4. score_lead()  -> discard anything below 0.4
  5. Return valid leads

Rate limits: max 10 req/s; 0.1 s delay between calls.
On 429: wait 60 s and retry (up to MAX_RETRIES times).

Usage:
    from scrapers.google_maps import GoogleMapsScraper
    scraper = GoogleMapsScraper()
    leads = scraper.scrape_query("hair accessories wholesaler in Mumbai")
"""

import re
import time
from datetime import datetime
from typing import Optional

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_fixed,
)

from config import config
from processors.filter import rule_filter
from processors.scorer import score_lead
from utils.logger import get_logger

log = get_logger(__name__)

_TEXT_SEARCH_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
_PLACE_DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"

_DETAIL_FIELDS = (
    "name,formatted_phone_number,international_phone_number,"
    "formatted_address,geometry,rating,user_ratings_total,"
    "website,url,business_status,types,address_components"
)

_REQUEST_DELAY = 0.15  # seconds between API calls (keeps us under 10 req/s)


class GoogleMapsScraper:
    """
    Scrapes Google Maps Places API for wholesale hair accessories leads.

    Attributes:
        api_key: Google Places API key from config.
        session: Persistent requests.Session for connection reuse.
    """

    def __init__(self) -> None:
        self.api_key = config.GOOGLE_MAPS_API_KEY
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "DadLeadsAgent/1.0"
        self._api_calls = 0

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def scrape_query(self, query: str) -> list[dict]:
        """
        Run a single text-search query and return qualified leads.

        Args:
            query: Free-text search string, e.g.
                   "hair accessories wholesaler in Mumbai"

        Returns:
            List of lead dicts that passed filter + scoring.
        """
        log.info(f"[Maps] Scraping query: '{query}'")
        leads: list[dict] = []

        place_ids = self._text_search(query)
        if not place_ids:
            log.warning(f"[Maps] No results for query: '{query}'")
            return leads

        log.info(f"[Maps] Found {len(place_ids)} places -- fetching details...")

        for pid in place_ids:
            time.sleep(_REQUEST_DELAY)
            detail = self._place_details(pid)
            if not detail:
                continue

            lead = self._build_lead(detail, query)
            if not rule_filter(lead):
                continue

            result = score_lead(lead)
            lead["confidence_score"] = round(result["score"], 3)
            lead["lead_temperature"] = result["temperature"]
            leads.append(lead)
            log.log_lead_found(lead["business_name"], "google_maps")

        log.info(f"[Maps] Query done: {len(leads)} qualified leads from '{query}'")
        return leads

    def scrape_queries(
        self,
        queries: list[str],
        checkpoint=None,
    ) -> list[dict]:
        """
        Run multiple queries, skipping any already marked complete.

        Args:
            queries:    List of query strings.
            checkpoint: Optional Checkpoint instance for resume support.

        Returns:
            All qualified leads across all queries.
        """
        all_leads: list[dict] = []

        for i, query in enumerate(queries):
            if checkpoint and checkpoint.is_query_done(query):
                log.debug(f"[Maps] Skipping completed query ({i+1}/{len(queries)}): '{query}'")
                continue

            log.info(f"[Maps] Query {i+1}/{len(queries)}: '{query}'")
            if checkpoint:
                checkpoint.update_query_index(i)

            try:
                leads = self.scrape_query(query)
                all_leads.extend(leads)

                if checkpoint:
                    checkpoint.mark_query_complete(query)
                    checkpoint.increment_leads(found=len(leads))

                if (i + 1) % 10 == 0:
                    log.info(f"[Maps] Progress: {i+1}/{len(queries)} queries, "
                             f"{len(all_leads)} total leads so far")

            except _QuotaExceededError:
                log.error(
                    "[Maps] API quota exceeded. Save checkpoint and stop.\n"
                    "Check your quota at: Google Cloud Console -> APIs & Services -> Quotas"
                )
                if checkpoint:
                    checkpoint.mark_query_failed(query, "quota_exceeded")
                break

            except Exception as exc:
                log.error(f"[Maps] Unexpected error on query '{query}': {exc}")
                if checkpoint:
                    checkpoint.mark_query_failed(query, str(exc))

            time.sleep(_REQUEST_DELAY)

        return all_leads

    # ------------------------------------------------------------------
    # Private: API calls
    # ------------------------------------------------------------------

    @retry(
        retry=retry_if_exception_type(requests.RequestException),
        stop=stop_after_attempt(3),
        wait=wait_fixed(5),
        reraise=True,
    )
    def _text_search(self, query: str) -> list[str]:
        """
        Call Places Text Search and return a list of place_ids.

        Args:
            query: Search text.

        Returns:
            List of place_id strings (may be empty).

        Raises:
            _QuotaExceededError: on 429 or OVER_QUERY_LIMIT.
            requests.RequestException: on network failure (retried).
        """
        params = {
            "query": query,
            "key": self.api_key,
            "region": "in",
            "language": "en",
        }
        self._api_calls += 1
        log.debug(f"[Maps] Text Search (call #{self._api_calls}): '{query}'")

        resp = self._get(_TEXT_SEARCH_URL, params)
        data = resp.json()

        status = data.get("status", "")
        if status == "OVER_QUERY_LIMIT":
            log.warning("[Maps] Rate limited -- waiting 60 seconds...")
            time.sleep(60)
            raise _QuotaExceededError("OVER_QUERY_LIMIT")

        if status not in ("OK", "ZERO_RESULTS"):
            log.warning(f"[Maps] Text Search status: {status}  query='{query}'")
            return []

        return [r["place_id"] for r in data.get("results", []) if "place_id" in r]

    @retry(
        retry=retry_if_exception_type(requests.RequestException),
        stop=stop_after_attempt(3),
        wait=wait_fixed(3),
        reraise=False,
    )
    def _place_details(self, place_id: str) -> Optional[dict]:
        """
        Fetch full details for a single place_id.

        Args:
            place_id: Google Maps place ID string.

        Returns:
            Raw 'result' dict from the Places API, or None on error.
        """
        params = {
            "place_id": place_id,
            "fields": _DETAIL_FIELDS,
            "key": self.api_key,
            "language": "en",
        }
        self._api_calls += 1
        log.debug(f"[Maps] Place Details (call #{self._api_calls}): {place_id}")

        resp = self._get(_PLACE_DETAILS_URL, params)
        data = resp.json()

        status = data.get("status", "")
        if status == "OK":
            return data.get("result")
        if status == "OVER_QUERY_LIMIT":
            log.warning("[Maps] Rate limited on details call -- waiting 60 s...")
            time.sleep(60)
        else:
            log.warning(f"[Maps] Place Details status: {status}  place_id={place_id}")
        return None

    def _get(self, url: str, params: dict) -> requests.Response:
        """
        HTTP GET with 429 handling.

        Args:
            url:    API endpoint.
            params: Query parameters.

        Returns:
            Response object.

        Raises:
            requests.RequestException: on non-429 HTTP error.
        """
        resp = self.session.get(url, params=params, timeout=15)
        if resp.status_code == 429:
            log.warning("[Maps] HTTP 429 -- waiting 60 seconds before retry...")
            time.sleep(60)
            resp = self.session.get(url, params=params, timeout=15)
        resp.raise_for_status()
        return resp

    # ------------------------------------------------------------------
    # Private: lead construction
    # ------------------------------------------------------------------

    @staticmethod
    def _build_lead(detail: dict, query: str) -> dict:
        """
        Convert a Places API result dict into a lead dict.

        Args:
            detail: Raw 'result' from Places API.
            query:  The original search query (used to derive city guess).

        Returns:
            Lead dict with all standard fields populated.
        """
        name    = detail.get("name", "")
        phone   = (
            detail.get("formatted_phone_number", "")
            or detail.get("international_phone_number", "")
        )
        phone   = _normalise_phone(phone)
        address = detail.get("formatted_address", "")
        rating  = detail.get("rating", "")
        reviews = detail.get("user_ratings_total", "")
        website = detail.get("website", "")
        maps_url = detail.get("url", "")
        biz_type = _infer_business_type(detail.get("types", []))

        city, area = _parse_city_area(detail.get("address_components", []), address)
        if not city:
            city = _guess_city_from_query(query)

        return {
            "business_name":   name,
            "phone":           phone,
            "whatsapp":        phone,
            "city":            city,
            "area_market":     area,
            "full_address":    address,
            "business_type":   biz_type,
            "products_sold":   "hair accessories",
            "source":          "google_maps",
            "rating":          str(rating),
            "review_count":    str(reviews),
            "website":         website,
            "maps_url":        maps_url,
            "indiamart_url":   "",
            "confidence_score": "",
            "lead_temperature": "",
            "date_added":      datetime.now().strftime("%Y-%m-%d"),
            # extra fields used by filter/scorer
            "description":     f"{biz_type} {name}".lower(),
            "category":        biz_type,
        }


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _normalise_phone(raw: str) -> str:
    """Strip non-digit chars; remove leading +91 / 91 country code."""
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return digits


def _parse_city_area(components: list[dict], fallback_address: str) -> tuple[str, str]:
    """Extract city and sub-locality from address_components."""
    city = area = ""
    for comp in components:
        types = comp.get("types", [])
        long_name = comp.get("long_name", "")
        if "locality" in types and not city:
            city = long_name
        elif "sublocality" in types and not area:
            area = long_name
        elif "administrative_area_level_2" in types and not city:
            city = long_name
    return city, area


def _guess_city_from_query(query: str) -> str:
    """Pull a city name from the query string as a last resort."""
    from config import CITIES
    q_lower = query.lower()
    for c in CITIES:
        if c.lower() in q_lower:
            return c
    return ""


def _infer_business_type(types: list[str]) -> str:
    """Map Google place types to a human-readable business type."""
    type_map = {
        "store":         "Retail Store",
        "shopping_mall": "Market",
        "establishment": "Business",
        "point_of_interest": "Business",
        "general_contractor": "Supplier",
        "clothing_store": "Retail Store",
    }
    for t in types:
        if t in type_map:
            return type_map[t]
    return "Business"


class _QuotaExceededError(Exception):
    """Raised when the Google Places API quota is exhausted."""
