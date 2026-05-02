"""
DadLeadsAgent - Confidence Scorer

Scores leads from 0.0 to 1.0 based on how likely the business is to be
a genuine bulk buyer of imitation hair accessories.

Temperature bands:
  0.8 - 1.0  HOT   -- strong wholesale buyer signal
  0.6 - 0.79 WARM  -- likely buyer
  0.4 - 0.59 COLD  -- possible buyer
  < 0.4      SKIP  -- exclude from output

Usage:
    from processors.scorer import score_lead, get_temperature
    result = score_lead(lead_dict)
    # result: {"score": 0.75, "temperature": "WARM", "breakdown": {...}}
"""

from config import PRODUCT_KEYWORDS, WHOLESALE_MARKET_KEYWORDS
from utils.logger import get_logger

log = get_logger(__name__)

_WHOLESALE_SIGNALS  = ["wholesale", "wholesaler", "wholesalers"]
_SUPPLIER_SIGNALS   = ["supplier", "distributor", "exporter", "manufacturer"]
_BULK_SIGNALS       = ["bulk", "bulk order", "bulk supply"]
_RETAIL_PENALTY     = ["retail only", "retail store", "single piece", "no wholesale"]
_LUXURY_PENALTY     = ["luxury", "premium brand", "designer label", "high-end boutique"]

_MIN_SCORE_TO_INCLUDE = 0.0   # include all leads -- dad reviews manually


def score_lead(lead: dict) -> dict:
    """
    Compute a confidence score and temperature label for a lead.

    Args:
        lead: Dict with keys: business_name, description, category,
              products_sold, area_market, rating, phone.

    Returns:
        Dict with keys:
          score       (float 0.0-1.0)
          temperature (str: HOT / WARM / COLD / SKIP)
          breakdown   (dict: each scoring rule -> delta)
    """
    name     = str(lead.get("business_name", "")).lower()
    desc     = str(lead.get("description", "")).lower()
    category = str(lead.get("category", "")).lower()
    products = str(lead.get("products_sold", "")).lower()
    area     = str(lead.get("area_market", "")).lower()

    combined = f"{name} {desc} {category} {products}"

    score = 0.0
    breakdown: dict[str, float] = {}

    # +0.30 wholesale signal in name/desc
    if any(s in combined for s in _WHOLESALE_SIGNALS):
        score += 0.30
        breakdown["wholesale_signal"] = 0.30

    # +0.20 supplier/distributor signal
    if any(s in combined for s in _SUPPLIER_SIGNALS):
        score += 0.20
        breakdown["supplier_signal"] = 0.20

    # +0.20 product keyword match
    if any(kw in combined for kw in PRODUCT_KEYWORDS):
        score += 0.20
        breakdown["product_keyword"] = 0.20

    # +0.15 located in known wholesale market
    market_combined = f"{area} {name} {desc}"
    if any(m in market_combined for m in WHOLESALE_MARKET_KEYWORDS):
        score += 0.15
        breakdown["wholesale_market_location"] = 0.15

    # +0.10 bulk signal
    if any(s in combined for s in _BULK_SIGNALS):
        score += 0.10
        breakdown["bulk_signal"] = 0.10

    # +0.05 has phone number
    if lead.get("phone"):
        score += 0.05
        breakdown["has_phone"] = 0.05

    # +0.05 rating > 4.0
    try:
        rating = float(lead.get("rating") or 0)
        if rating > 4.0:
            score += 0.05
            breakdown["high_rating"] = 0.05
    except (ValueError, TypeError):
        pass

    # -0.30 retail-only signals
    if any(s in combined for s in _RETAIL_PENALTY):
        score -= 0.30
        breakdown["retail_only_penalty"] = -0.30

    # -0.20 luxury/premium signals
    if any(s in combined for s in _LUXURY_PENALTY):
        score -= 0.20
        breakdown["luxury_penalty"] = -0.20

    score = max(0.0, min(1.0, round(score, 4)))
    temperature = get_temperature(score)

    log.debug(
        f"SCORED: '{lead.get('business_name', '?')}'  "
        f"score={score}  temp={temperature}"
    )

    return {
        "score": score,
        "temperature": temperature,
        "breakdown": breakdown,
    }


def get_temperature(score: float) -> str:
    """
    Convert a numeric score to a temperature label.

    Args:
        score: Float between 0.0 and 1.0.

    Returns:
        'HOT', 'WARM', 'COLD', or 'SKIP'.
    """
    if score >= 0.8:
        return "HOT"
    if score >= 0.6:
        return "WARM"
    if score >= _MIN_SCORE_TO_INCLUDE:
        return "COLD"
    return "SKIP"


def should_include(lead: dict) -> bool:
    """
    Return True if lead meets the minimum score threshold.

    Args:
        lead: Lead dict (same as score_lead input).

    Returns:
        True if the lead should be included in output.
    """
    result = score_lead(lead)
    return result["score"] >= _MIN_SCORE_TO_INCLUDE
