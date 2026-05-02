"""
Diagnostic: inspect the IndiaMart login page DOM after OTP is sent.
Run from project root:  python tests/debug_indiamart_login.py
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.sync_api import sync_playwright
from config import config


def run():
    print("\n--- IndiaMart Login DOM Inspector ---\n")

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
        page = context.new_page()

        print(f"  Navigating to: https://buyer.indiamart.com/login")
        page.goto("https://buyer.indiamart.com/login")
        page.wait_for_load_state("networkidle", timeout=30000)
        page.wait_for_timeout(2000)

        # -- Dump ALL inputs on page BEFORE phone entry --
        print("\n  === Inputs BEFORE phone entry ===")
        inputs = page.query_selector_all("input")
        for el in inputs:
            attrs = page.evaluate("""el => {
                const o = {};
                for (const a of el.attributes) o[a.name] = a.value;
                o._visible = el.offsetParent !== null;
                o._tag = el.tagName;
                return o;
            }""", el)
            print(f"    {attrs}")

        # -- Fill phone --
        print(f"\n  Filling phone: {config.INDIAMART_PHONE}")
        phone_el = page.query_selector(
            "input[type='tel'], input[placeholder*='Mobile'], "
            "input[placeholder*='mobile'], input[placeholder*='phone'], "
            "input[name='mobile'], input[id*='mobile']"
        )
        if not phone_el:
            print("  ERROR: Could not find phone input!")
            input("  Press Enter to close...")
            return

        phone_el.click()
        page.wait_for_timeout(1000)
        phone_el.fill(config.INDIAMART_PHONE)
        page.wait_for_timeout(1000)

        # -- Click Send OTP --
        print("  Clicking Send OTP button...")
        btns = page.query_selector_all("button")
        print("  Buttons found:")
        for b in btns:
            txt = b.inner_text().strip()
            typ = b.get_attribute("type") or ""
            cls = b.get_attribute("class") or ""
            print(f"    text='{txt}'  type='{typ}'  class='{cls[:60]}'")

        send_btn = page.query_selector(
            "button:has-text('Send OTP'), button:has-text('Get OTP'), "
            "button:has-text('SEND OTP'), button[type='submit']"
        )
        if send_btn:
            send_btn.click()
        else:
            print("  ERROR: Could not find Send OTP button")
            input("  Press Enter to close...")
            return

        # -- Wait for OTP field to appear --
        print("  Waiting 4 seconds for OTP field to appear...")
        page.wait_for_timeout(4000)

        # -- Dump ALL inputs AFTER Send OTP clicked --
        print("\n  === Inputs AFTER clicking Send OTP ===")
        inputs2 = page.query_selector_all("input")
        for el in inputs2:
            attrs = page.evaluate("""el => {
                const o = {};
                for (const a of el.attributes) o[a.name] = a.value;
                o._visible = el.offsetParent !== null;
                o._tag = el.tagName;
                return o;
            }""", el)
            print(f"    {attrs}")

        # -- Also dump the full page HTML for analysis --
        html_path = Path("data/login_page_debug.html")
        html_path.write_text(page.content(), encoding="utf-8")
        print(f"\n  Full page HTML saved to: {html_path}")

        # -- Screenshot --
        shot_path = Path("data/login_screenshot.png")
        page.screenshot(path=str(shot_path), full_page=True)
        print(f"  Screenshot saved to: {shot_path}")

        input("\n  Review output above. Press Enter to close browser...")
        browser.close()

    print("\n  Done. Check data/login_page_debug.html and data/login_screenshot.png\n")


if __name__ == "__main__":
    run()
