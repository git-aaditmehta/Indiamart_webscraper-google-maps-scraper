"""
Debug: find the real supplier card selector on IndiaMart search results.
Loads cookies.json so no login needed.
Run from project root:  python tests/debug_indiamart_cards.py
"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.sync_api import sync_playwright
from config import config

QUERY = "hair accessories wholesaler Mumbai"
URL   = f"https://www.indiamart.com/search.mp?ss=hair+accessories+wholesaler+Mumbai"


def run():
    print(f"\n--- IndiaMart Card Selector Debug ---\n")
    print(f"  URL: {URL}\n")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )

        # Load saved cookies so we're already logged in
        if config.COOKIES_PATH.exists():
            cookies = json.loads(config.COOKIES_PATH.read_text(encoding="utf-8"))
            context.add_cookies(cookies)
            print(f"  Loaded {len(cookies)} cookies from {config.COOKIES_PATH}")
        else:
            print("  WARNING: No cookies.json -- may not be logged in")

        page = context.new_page()
        page.goto(URL, timeout=30000, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)

        # Scroll to load lazy content
        for step in range(5):
            page.evaluate(f"window.scrollTo(0, {step * 800})")
            page.wait_for_timeout(600)
        page.wait_for_timeout(1000)

        # Dump every unique div class that appears more than 2 times
        print("\n  === Div classes appearing 3+ times (likely card containers) ===")
        class_counts: dict = page.evaluate("""() => {
            const counts = {};
            document.querySelectorAll('div[class]').forEach(el => {
                const cls = el.className.trim();
                if (cls) counts[cls] = (counts[cls] || 0) + 1;
            });
            return counts;
        }""")
        repeated = {k: v for k, v in class_counts.items() if v >= 3}
        for cls, count in sorted(repeated.items(), key=lambda x: -x[1])[:40]:
            print(f"    [{count:>3}x]  {cls[:80]}")

        # Try common IndiaMart selectors and report count
        print("\n  === Selector hit counts ===")
        candidates = [
            "div.organic-box",
            "div.supplierCont",
            "div.card-body",
            "div[class*='organic']",
            "div[class*='supplier']",
            "div[class*='prod']",
            "div[class*='card']",
            "div[class*='listing']",
            "div[class*='result']",
            "div[class*='search']",
            "div[class*='company']",
            "div[class*='bsrCont']",
            "div[class*='atag']",
            "div[class*='imprtd']",
            "li.organic",
            "li[class*='prod']",
            "li[class*='card']",
        ]
        for sel in candidates:
            try:
                count = len(page.query_selector_all(sel))
                if count > 0:
                    print(f"    {count:>3}  {sel}")
            except Exception:
                pass

        # Show first supplier name found using most likely selectors
        print("\n  === First text from top candidate elements ===")
        for sel in ["div.organic-box", "div[class*='organic']", "div[class*='bsr']"]:
            els = page.query_selector_all(sel)
            if els:
                try:
                    txt = els[0].inner_text()[:120].replace('\n', ' ')
                    print(f"  {sel} -> '{txt}'")
                except Exception:
                    pass

        # Screenshot + HTML
        Path("data").mkdir(exist_ok=True)
        page.screenshot(path="data/indiamart_search.png", full_page=True)
        Path("data/indiamart_search.html").write_text(
            page.content(), encoding="utf-8"
        )
        print("\n  Saved: data/indiamart_search.png")
        print("  Saved: data/indiamart_search.html")

        input("\n  Press Enter to close browser...")
        browser.close()

    print("\nDone.\n")


if __name__ == "__main__":
    run()
