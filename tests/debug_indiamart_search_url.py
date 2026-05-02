"""
Debug: find the real IndiaMart search URL when logged in as buyer.
Uses saved cookies. Run from project root:
    python tests/debug_indiamart_search_url.py
"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.sync_api import sync_playwright
from config import config

SEARCH_TERM = "hair accessories wholesaler"


def dump_cards(page):
    print(f"\n  Current URL : {page.url}")
    print(f"  Page title  : {page.title()[:70]}")
    print("\n  --- Card selector hits ---")
    candidates = [
        "div.box", "div.organic-box", "div.supplierCont",
        "div[class*='organic']", "div[class*='supplier']",
        "div[class*='prod-sec']", "div[class*='bsrCont']",
        "div[class*='lst']", "div[class*='result']",
        "div[class*='product']", "div[class*='catalog']",
        "div[class*='card']", "li[class*='prod']",
        "div.p-name", "div.sup-list",
    ]
    for sel in candidates:
        els = page.query_selector_all(sel)
        if els:
            try:
                txt = els[0].inner_text()[:70].replace("\n", " ")
            except Exception:
                txt = "(error reading text)"
            print(f"    [{len(els):>3}x] {sel:<35} -> '{txt}'")

    print("\n  --- Top repeating div classes (3+) ---")
    class_counts = page.evaluate("""() => {
        const c = {};
        document.querySelectorAll('div[class]').forEach(el => {
            const k = el.className.trim();
            if (k) c[k] = (c[k] || 0) + 1;
        });
        return c;
    }""")
    for cls, n in sorted(class_counts.items(), key=lambda x: -x[1]):
        if n >= 4:
            print(f"    [{n:>3}x]  {cls[:80]}")


def run():
    print("\n--- IndiaMart Search URL Finder ---\n")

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
        if config.COOKIES_PATH.exists():
            cookies = json.loads(config.COOKIES_PATH.read_text(encoding="utf-8"))
            context.add_cookies(cookies)
            print(f"  Loaded {len(cookies)} cookies")

        page = context.new_page()

        # --- Attempt 1: use buyer.indiamart.com search box + Enter ---
        print("\n  [Attempt 1] buyer.indiamart.com -- search box + Enter")
        page.goto("https://buyer.indiamart.com/", timeout=30000,
                  wait_until="domcontentloaded")
        page.wait_for_timeout(2000)

        search_box = page.query_selector("input[name='ss']")
        if search_box:
            search_box.click()
            page.wait_for_timeout(300)
            search_box.fill(SEARCH_TERM)
            page.wait_for_timeout(500)
            search_box.press("Enter")
            page.wait_for_load_state("networkidle", timeout=20000)
            page.wait_for_timeout(3000)

            # Scroll to trigger lazy loading
            for i in range(6):
                page.evaluate(f"window.scrollTo(0, {i * 600})")
                page.wait_for_timeout(400)
            page.wait_for_timeout(1000)

            dump_cards(page)

            Path("data").mkdir(exist_ok=True)
            page.screenshot(path="data/search_attempt1.png", full_page=True)
            Path("data/search_attempt1.html").write_text(
                page.content(), encoding="utf-8"
            )
            print("\n  Saved: data/search_attempt1.png  /  search_attempt1.html")
        else:
            print("  ERROR: search box not found on buyer.indiamart.com")

        # --- Attempt 2: try www.indiamart.com with search param directly ---
        test_urls = [
            f"https://www.indiamart.com/search.mp?ss={SEARCH_TERM.replace(' ', '+')}",
            f"https://dir.indiamart.com/search.mp?ss={SEARCH_TERM.replace(' ', '+')}",
            f"https://www.indiamart.com/proddetail/hair-accessories.html",
        ]
        for url in test_urls:
            print(f"\n  [Direct URL] {url}")
            page.goto(url, timeout=20000, wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            print(f"  Final URL: {page.url}")
            print(f"  Title    : {page.title()[:60]}")

        input("\n  Review browser + output. Press Enter to close...")
        browser.close()

    print("\nDone.\n")


if __name__ == "__main__":
    run()
