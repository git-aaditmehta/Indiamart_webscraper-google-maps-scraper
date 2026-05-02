"""
DadLeadsAgent - Relevance Filter

Single function rule_filter() that accepts or rejects a lead based on
negative-keyword matching against business name, description, and category.

Any lead that contains a negative keyword is rejected immediately --
these are businesses (salons, wig sellers, etc.) that will never buy
bulk imitation hair accessories.

Usage:
    from processors.filter import rule_filter
    if rule_filter(lead_dict):
        # lead is relevant -- proceed to scoring
"""

from config import NEGATIVE_KEYWORDS
from utils.logger import get_logger

log = get_logger(__name__)


def rule_filter(lead: dict) -> bool:
    """
    Accept or reject a lead based on negative-keyword rules.

    Checks business_name + description + category (all lowercased) for
    any negative keyword. Rejects on first match.

    Args:
        lead: Dict with at least these optional keys:
              business_name, description, category, products_sold

    Returns:
        True  -- lead is relevant, proceed to scoring
        False -- lead rejected, discard
    """
    name     = str(lead.get("business_name", "")).lower()
    desc     = str(lead.get("description", "")).lower()
    category = str(lead.get("category", "")).lower()
    products = str(lead.get("products_sold", "")).lower()

    combined = f"{name} {desc} {category} {products}"

    for kw in NEGATIVE_KEYWORDS:
        if kw.lower() in combined:
            log.info(
                f"FILTERED OUT: '{lead.get('business_name', 'unknown')}' "
                f"-- contains '{kw}'"
            )
            return False

    return True
