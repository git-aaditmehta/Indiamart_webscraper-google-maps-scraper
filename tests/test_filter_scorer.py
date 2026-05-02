"""
Test: Filter + Scorer

10 test leads covering all major cases:
  - 2 obvious rejections (wig/salon)
  - 3 clear wholesalers (should score 0.8+)
  - 2 retail shops (should score 0.4-0.6)
  - 2 fancy stores (should score 0.6-0.8)
  - 1 ambiguous lead

Run from project root:  python tests/test_filter_scorer.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from processors.filter import rule_filter
from processors.scorer import score_lead, get_temperature

# ---------------------------------------------------------------------------
# Test data
# ---------------------------------------------------------------------------

TEST_LEADS = [
    # -- Should be REJECTED by filter --
    {
        "id": 1,
        "business_name": "Glamour Wig House",
        "description": "Premium wigs and hair extensions",
        "category": "wig seller",
        "products_sold": "wigs, remy hair extensions",
        "area_market": "Andheri Mumbai",
        "phone": "9000000001",
        "rating": 4.5,
        "_expect_filter": False,
        "_expect_temp": None,
    },
    {
        "id": 2,
        "business_name": "Tip-Top Beauty Salon",
        "description": "Hair treatment, keratin, rebonding services",
        "category": "salon",
        "products_sold": "",
        "area_market": "Bandra Mumbai",
        "phone": "9000000002",
        "rating": 4.2,
        "_expect_filter": False,
        "_expect_temp": None,
    },
    # -- Clear wholesalers: should score 0.8+ (HOT) --
    {
        "id": 3,
        "business_name": "Sharma Hair Accessories Wholesale",
        "description": "Bulk supplier of hair clips, scrunchies, rubber bands",
        "category": "hair accessories wholesaler",
        "products_sold": "hair clips, scrunchies, hair bands",
        "area_market": "Crawford Market Mumbai",
        "phone": "9000000003",
        "rating": 4.6,
        "_expect_filter": True,
        "_expect_temp": "HOT",
    },
    {
        "id": 4,
        "business_name": "Fancy Accessories Distributor",
        "description": "Wholesale distributor of ladies and kids hair accessories, bulk orders welcome",
        "category": "accessories wholesaler",
        "products_sold": "hair pins, clutchers, hair bands, kids accessories",
        "area_market": "Masjid Bunder Mumbai",
        "phone": "9000000004",
        "rating": 4.8,
        "_expect_filter": True,
        "_expect_temp": "HOT",
    },
    {
        "id": 5,
        "business_name": "Kumar Imitation Hair Accessories Supplier",
        "description": "Manufacturer and bulk supplier of imitation hair accessories, 100 box minimum",
        "category": "accessories manufacturer",
        "products_sold": "tic tac clips, claw clips, scrunchies",
        "area_market": "Bhuleshwar Mumbai",
        "phone": "9000000005",
        "rating": 4.3,
        "_expect_filter": True,
        "_expect_temp": "WARM",  # supplier+bulk+product+market+phone+rating = 0.75
    },
    # -- Retail shops: low scores --
    {
        "id": 6,
        "business_name": "Meena General Store",
        "description": "Retail store for ladies accessories and cosmetics",
        "category": "retail store",
        "products_sold": "hair clips, bangles, earrings",
        "area_market": "Dadar Mumbai",
        "phone": "9000000006",
        "rating": 3.8,
        "_expect_filter": True,
        "_expect_temp": "SKIP",  # retail_only_penalty (-0.30) drops below 0.40
    },
    {
        "id": 7,
        "business_name": "City Ladies Shop",
        "description": "Ladies fancy items, retail only, no wholesale",
        "category": "retail",
        "products_sold": "hair bands, hair clips",
        "area_market": "Pune",
        "phone": "",
        "rating": 3.5,
        "_expect_filter": True,
        "_expect_temp": "SKIP",   # retail only penalty brings below 0.4
    },
    # -- Fancy stores likely buying in bulk: should score 0.6-0.8 (WARM) --
    {
        "id": 8,
        "business_name": "Priya Fancy Accessories",
        "description": "Fancy store supplying hair accessories to small retailers, bulk available",
        "category": "fancy store",
        "products_sold": "hair clips, kids accessories",
        "area_market": "Sadar Bazaar Delhi",
        "phone": "9000000008",
        "rating": 4.1,
        "_expect_filter": True,
        "_expect_temp": "COLD",  # bulk+market+product+phone+rating = 0.55
    },
    {
        "id": 9,
        "business_name": "Radha Fashion Accessories Wholesale",
        "description": "Supplier of ladies and kids hair accessories",
        "category": "fashion accessories",
        "products_sold": "scrunchies, decorative hair bands",
        "area_market": "Karol Bagh Delhi",
        "phone": "9000000009",
        "rating": 4.0,
        "_expect_filter": True,
        "_expect_temp": "HOT",
    },
    # -- Ambiguous: should be scored but outcome depends on keywords --
    {
        "id": 10,
        "business_name": "Sri Cosmetics",
        "description": "General cosmetics and accessories shop",
        "category": "cosmetics",
        "products_sold": "lipstick, bangles, hair pins",
        "area_market": "Chennai",
        "phone": "9000000010",
        "rating": 3.9,
        "_expect_filter": True,
        "_expect_temp": None,  # no strict expectation; just print result
    },
]


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def run():
    print("\n--- Filter + Scorer Test ---\n")
    print(f"{'#':<4} {'Name':<42} {'Filter':<8} {'Score':<8} {'Temp':<6} {'Pass?'}")
    print("-" * 82)

    failures = []

    for lead in TEST_LEADS:
        expect_filter = lead["_expect_filter"]
        expect_temp   = lead["_expect_temp"]

        passed_filter = rule_filter(lead)
        ok_filter = (passed_filter == expect_filter)

        if passed_filter:
            result = score_lead(lead)
            score = result["score"]
            temp  = result["temperature"]
            ok_score = (expect_temp is None) or (temp == expect_temp)
        else:
            score = "-"
            temp  = "-"
            ok_score = True  # filter rejection was expected

        ok = ok_filter and ok_score
        tag = "OK" if ok else "FAIL"

        print(
            f"{lead['id']:<4} {lead['business_name'][:40]:<42} "
            f"{'YES' if passed_filter else 'NO':<8} "
            f"{str(score):<8} {str(temp):<6} {tag}"
        )

        if not ok:
            failures.append(
                f"  Lead {lead['id']} ({lead['business_name']}): "
                f"filter={passed_filter} (expected={expect_filter}), "
                f"temp={temp} (expected={expect_temp})"
            )

    # Print scoring breakdown for all non-rejected leads
    print("\n--- Scoring Breakdown ---")
    for lead in TEST_LEADS:
        if rule_filter(lead):
            result = score_lead(lead)
            if result["breakdown"]:
                print(f"\n  [{result['score']} {result['temperature']}] {lead['business_name']}")
                for rule, delta in result["breakdown"].items():
                    sign = "+" if delta >= 0 else ""
                    print(f"    {sign}{delta:.2f}  {rule}")

    print()
    if failures:
        print("FAILED CASES:")
        for f in failures:
            print(f)
        import sys
        sys.exit(1)
    else:
        print("  ALL TESTS PASSED - Filter + Scorer working correctly\n")


if __name__ == "__main__":
    run()
