"""
Debug: dump every input on the OTP screen with full outerHTML.
Run from project root:  python tests/debug_otp_field.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.sync_api import sync_playwright
from config import config


def run():
    print("\n--- OTP Screen Full Dump ---\n")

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

        # 1. Open login page
        page.goto("https://buyer.indiamart.com/login")
        page.wait_for_load_state("networkidle", timeout=30000)
        page.wait_for_timeout(2000)

        # 2. Fill phone
        print(f"  Filling: input[name='mobile'] = {config.INDIAMART_PHONE}")
        page.locator("input[name='mobile']").click()
        page.wait_for_timeout(500)
        page.locator("input[name='mobile']").type(config.INDIAMART_PHONE, delay=80)
        page.wait_for_timeout(2000)

        # 3. Click Send OTP
        print("  Clicking: button.nrp-submit-btn")
        page.locator("button.nrp-submit-btn").click()

        # 4. Wait 5000ms
        print("  Waiting 5000ms for OTP screen...")
        page.wait_for_timeout(5000)

        # 5. Dump ALL inputs with full outerHTML
        print("\n  === AFTER OTP SCREEN ===\n")
        print("  -- INPUTS --")
        inputs = page.query_selector_all("input")
        print(f"  Total inputs found: {len(inputs)}\n")
        for i, el in enumerate(inputs):
            try:
                info = page.evaluate("""el => ({
                    outerHTML:   el.outerHTML,
                    class:       el.className,
                    name:        el.name,
                    id:          el.id,
                    type:        el.type,
                    maxlength:   el.maxLength,
                    placeholder: el.placeholder,
                    value_prop:  el.value,
                    visible:     el.offsetParent !== null,
                    display:     window.getComputedStyle(el).display,
                    visibility:  window.getComputedStyle(el).visibility,
                })""", el)
                print(f"  INPUT[{i}]:")
                for k, v in info.items():
                    print(f"    {k}: {v}")
                print()
            except Exception as e:
                print(f"  INPUT[{i}]: error reading -- {e}\n")

        print("  -- BUTTONS --")
        buttons = page.query_selector_all("button")
        print(f"  Total buttons found: {len(buttons)}\n")
        for i, b in enumerate(buttons):
            try:
                info = page.evaluate("""el => ({
                    outerHTML: el.outerHTML,
                    text:      el.innerText.trim(),
                    class:     el.className,
                    type:      el.type,
                    visible:   el.offsetParent !== null,
                })""", b)
                print(f"  BUTTON[{i}]:")
                for k, v in info.items():
                    print(f"    {k}: {v}")
                print()
            except Exception as e:
                print(f"  BUTTON[{i}]: error -- {e}\n")

        # 6. Save screenshot and HTML
        Path("data").mkdir(exist_ok=True)
        page.screenshot(path="data/otp_debug.png", full_page=True)
        Path("data/otp_debug.html").write_text(page.content(), encoding="utf-8")
        print("  Saved: data/otp_debug.png")
        print("  Saved: data/otp_debug.html")

        input("\n  Press Enter to close browser...")
        browser.close()

    print("\nDone.\n")


if __name__ == "__main__":
    run()
