"""
DadLeadsAgent - Query Generator

Generates all search query combinations for IndiaMart and Google Maps.
Priority queries (Mumbai + wholesale market combinations) are placed first
because they have the highest chance of finding genuine wholesale buyers.

Usage:
    from utils.queries import QueryGenerator
    qg = QueryGenerator()
    indiamart_qs  = qg.indiamart_queries()
    maps_qs       = qg.google_maps_queries()
    priority_qs   = qg.priority_queries()
"""

from utils.logger import get_logger
from config import CITIES, MARKETS, SEARCH_QUERIES

log = get_logger(__name__)

# Mumbai wholesale market names (plain form, used in priority queries)
_MUMBAI_MARKETS = [
    "Crawford Market Mumbai",
    "Masjid Bunder Mumbai",
    "Bhuleshwar Mumbai",
    "Dadar Mumbai",
]


class QueryGenerator:
    """Builds deduplicated lists of search queries for each scraper."""

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def indiamart_queries(self) -> list[str]:
        """
        Return all IndiaMart search queries.

        Combines SEARCH_QUERIES x CITIES and SEARCH_QUERIES x MARKETS,
        deduplicates, and places priority queries first.

        Returns:
            Ordered list of query strings; no duplicates.
        """
        priority = self.priority_queries()
        city_qs  = self._city_queries()
        market_qs = self._market_queries()

        all_qs = self._dedupe(priority + city_qs + market_qs)
        log.info(f"IndiaMart queries generated: {len(all_qs)} total")
        return all_qs

    def google_maps_queries(self) -> list[str]:
        """
        Return all Google Maps search queries.

        Same combinations as IndiaMart but formatted for the Places API
        text-search endpoint (slightly shorter, no 'in' connector).

        Returns:
            Ordered list of query strings; no duplicates.
        """
        priority = self._maps_priority_queries()

        city_qs: list[str] = []
        for q in SEARCH_QUERIES:
            for city in CITIES:
                city_qs.append(f"{q} {city}")

        market_qs: list[str] = []
        for q in SEARCH_QUERIES:
            for market in MARKETS:
                market_qs.append(f"{q} {market}")

        all_qs = self._dedupe(priority + city_qs + market_qs)
        log.info(f"Google Maps queries generated: {len(all_qs)} total")
        return all_qs

    def priority_queries(self) -> list[str]:
        """
        Return high-value queries (Mumbai + wholesale markets) for IndiaMart.

        These run first because Mumbai wholesale markets are the most
        likely source of genuine bulk buyers for imitation hair accessories.

        Returns:
            List of priority query strings.
        """
        qs: list[str] = []

        # Mumbai city queries
        for q in SEARCH_QUERIES:
            qs.append(f"{q} in Mumbai")

        # Mumbai wholesale market queries
        for q in SEARCH_QUERIES:
            for market in _MUMBAI_MARKETS:
                qs.append(f"{q} {market}")

        return self._dedupe(qs)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _city_queries(self) -> list[str]:
        qs: list[str] = []
        for q in SEARCH_QUERIES:
            for city in CITIES:
                qs.append(f"{q} in {city}")
        return qs

    def _market_queries(self) -> list[str]:
        qs: list[str] = []
        for q in SEARCH_QUERIES:
            for market in MARKETS:
                qs.append(f"{q} {market}")
        return qs

    def _maps_priority_queries(self) -> list[str]:
        qs: list[str] = []
        for q in SEARCH_QUERIES:
            qs.append(f"{q} Mumbai")
        for q in SEARCH_QUERIES:
            for market in _MUMBAI_MARKETS:
                qs.append(f"{q} {market}")
        return self._dedupe(qs)

    @staticmethod
    def _dedupe(queries: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for q in queries:
            key = q.strip().lower()
            if key not in seen:
                seen.add(key)
                result.append(q.strip())
        return result
