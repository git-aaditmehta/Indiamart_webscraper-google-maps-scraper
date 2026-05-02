"""
DadLeadsAgent - IndiaMart Playwright Scraper

Automates IndiaMart search using a headed Chromium browser.
Uses OTP-based login (one-time) and saves cookies for future runs.

Phase A: Login  -- OTP flow, saves cookies.json
Phase B: Scrape -- for each query, paginate results, extract contacts

Human behaviour simulation:
  - Random delays between actions
  - Random scroll speeds
  - Mouse movement before clicks
  - Occasional long pauses

Usage:
    from scrapers.indiamart import IndiaMartScraper
    scraper = IndiaMartScraper()
    leads = scraper.scrape_query("hair accessories wholesaler Mumbai")
"""

import json
import random
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    TimeoutError as PlaywrightTimeout,
    sync_playwright,
)

from config import config
from processors.filter import rule_filter
from processors.scorer import score_lead
from utils.logger import get_logger

log = get_logger(__name__)

_BASE_URL    = "https://www.indiamart.com"
_SEARCH_URL  = "https://dir.indiamart.com/search.mp?ss={query}"
_LOGIN_URL   = "https://buyer.indiamart.com/login"

_PAGE_TIMEOUT   = 30_000   # ms
_ELEMENT_TIMEOUT = 10_000  # ms


class IndiaMartScraper:
    """
    Playwright-based IndiaMart scraper.

    Call login() once (or let scrape_query() call it automatically).
    Subsequent runs load cookies from cookies.json.
    """

    def __init__(self) -> None:
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        self._logged_in = False

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def login(self) -> bool:
        """
        Ensure the browser is logged in to IndiaMart.

        If cookies.json exists: loads cookies and skips OTP.
        Otherwise: opens browser, runs OTP flow, saves cookies.

        Returns:
            True if login succeeded, False otherwise.
        """
        self._start_browser(headless=False)

        if config.COOKIES_PATH.exists():
            log.info("Loading saved IndiaMart cookies...")
            self._load_cookies()
            if self._verify_login():
                log.info("IndiaMart session restored from cookies.")
                self._logged_in = True
                return True
            else:
                log.warning("Saved cookies are invalid -- running OTP login...")
                config.COOKIES_PATH.unlink(missing_ok=True)

        return self._otp_login()

    def scrape_query(self, query: str, max_pages: int = 3) -> list[dict]:
        """
        Scrape IndiaMart for a single search query.

        Args:
            query:     Search string.
            max_pages: How many result pages to scrape (default 3).

        Returns:
            List of qualified lead dicts.
        """
        if not self._logged_in:
            if not self.login():
                log.error("Cannot scrape -- IndiaMart login failed.")
                return []

        log.info(f"[IndiaMart] Scraping: '{query}'")
        leads: list[dict] = []

        for page_num in range(1, max_pages + 1):
            page_leads = self._scrape_page(query, page_num)
            if not page_leads and page_num > 1:
                log.info(f"[IndiaMart] No results on page {page_num} -- stopping pagination")
                break
            leads.extend(page_leads)
            if page_num < max_pages:
                _human_pause(3, 7)

        log.info(f"[IndiaMart] Query done: {len(leads)} leads from '{query}'")
        return leads

    def scrape_queries(
        self,
        queries: list[str],
        checkpoint=None,
        max_pages: int = 3,
    ) -> list[dict]:
        """
        Scrape multiple queries with checkpoint support.

        Args:
            queries:    List of search strings.
            checkpoint: Optional Checkpoint instance.
            max_pages:  Pages per query.

        Returns:
            All qualified leads.
        """
        if not self._logged_in:
            if not self.login():
                return []

        all_leads: list[dict] = []
        for i, query in enumerate(queries):
            if checkpoint and checkpoint.is_query_done(query):
                log.debug(f"[IndiaMart] Skip (done): '{query}'")
                continue

            log.info(f"[IndiaMart] Query {i+1}/{len(queries)}: '{query}'")
            if checkpoint:
                checkpoint.update_query_index(i)

            try:
                leads = self.scrape_query(query, max_pages=max_pages)
                all_leads.extend(leads)
                if checkpoint:
                    checkpoint.mark_query_complete(query)
                    checkpoint.increment_leads(found=len(leads))
            except _SessionExpiredError:
                log.error(
                    "[IndiaMart] Session expired mid-run.\n"
                    "Delete cookies.json and run again to re-authenticate."
                )
                if checkpoint:
                    checkpoint.mark_query_failed(query, "session_expired")
                break
            except Exception as exc:
                log.error(f"[IndiaMart] Error on query '{query}': {exc}")
                if checkpoint:
                    checkpoint.mark_query_failed(query, str(exc))

            _human_pause(
                config.MIN_DELAY_SECONDS,
                config.MAX_DELAY_SECONDS,
            )

        return all_leads

    def close(self) -> None:
        """Close the browser and Playwright instance."""
        try:
            if self._page:
                self._page.close()
            if self._context:
                self._context.close()
            if self._browser:
                self._browser.close()
            if self._playwright:
                self._playwright.stop()
        except Exception as exc:
            log.debug(f"Browser close error (non-fatal): {exc}")

    # ------------------------------------------------------------------
    # Private: login helpers
    # ------------------------------------------------------------------

    def _otp_login(self) -> bool:
        """
        Run the OTP-based IndiaMart login flow.

        Confirmed selectors (via DOM inspection):
          Phone input : input[name='mobile']   (type=text)
          Send OTP btn: button.nrp-submit-btn
          OTP boxes   : 4x input.nrp-otp-input (maxlength=1, no type attr)
          Verify btn  : button#submitVerify / button.nrp-verify-btn
        """
        page = self._page
        try:
            # 1. Navigate
            log.info(f"[IndiaMart] Opening login page: {_LOGIN_URL}")
            page.goto(_LOGIN_URL, timeout=_PAGE_TIMEOUT)
            page.wait_for_load_state("networkidle", timeout=_PAGE_TIMEOUT)
            page.wait_for_timeout(2000)

            # 2. Fill phone with real keystrokes so IndiaMart JS registers it
            log.info(f"[IndiaMart] Entering phone: {config.INDIAMART_PHONE}")
            page.locator("input[name='mobile']").click()
            page.wait_for_timeout(500)
            page.locator("input[name='mobile']").type(
                config.INDIAMART_PHONE, delay=80
            )
            page.wait_for_timeout(2000)

            # 3. Click Send OTP
            log.info("[IndiaMart] Clicking Send OTP...")
            page.locator("button.nrp-submit-btn").click()

            # 4. Wait for OTP boxes (fixed 5s -- confirmed by diagnostic)
            page.wait_for_timeout(5000)
            otp_count = page.locator("input.nrp-otp-input").count()
            log.info(f"[IndiaMart] OTP boxes found: {otp_count}")
            if otp_count == 0:
                log.error("[IndiaMart] OTP screen did not appear.")
                page.wait_for_timeout(5000)
                return False

            # 5. Ask for OTP AFTER boxes are confirmed present
            sep = "=" * 48
            print(f"\n{sep}")
            print(f"  OTP sent to {config.INDIAMART_PHONE}")
            print("  Enter OTP quickly (browser is waiting):")
            print(sep)
            otp = input("  Enter OTP: ").strip()
            print(f"  Got: {otp} -- filling boxes now...")

            # 6. Fill each digit with real keyboard press (React-compatible)
            for i, digit in enumerate(otp[:otp_count]):
                print(f"  Box {i+1}/4: '{digit}'")
                page.locator("input.nrp-otp-input").nth(i).click()
                page.wait_for_timeout(150)
                page.keyboard.press(digit)
                page.wait_for_timeout(200)
            page.wait_for_timeout(500)

            # 7. IndiaMart auto-submits when the 4th digit is typed.
            #    Wait briefly then check if the page already navigated.
            #    Only click Verify manually if still on the login screen.
            print(f"  URL after fill: {page.url}")
            page.wait_for_timeout(2000)
            if "login" not in page.url.lower():
                print("  Auto-submitted -- already navigated away from login.")
            else:
                print("  Still on login page -- clicking Verify manually...")
                log.info("[IndiaMart] Clicking Verify...")
                try:
                    page.locator("button#submitVerify").click(timeout=5000)
                except PlaywrightTimeout:
                    # Button gone means auto-submit already happened
                    print("  Verify button gone -- auto-submit confirmed.")

            # 8. Wait for navigation to fully settle
            page.wait_for_load_state("networkidle", timeout=_PAGE_TIMEOUT)
            page.wait_for_timeout(2000)
            print(f"  URL after load: {page.url}")

            # 9. Check login succeeded
            logged_in = self._verify_login()
            print(f"  Login check: {logged_in}")
            if not logged_in:
                log.error("[IndiaMart] Login verification failed after OTP.")
                page.wait_for_timeout(5000)
                return False

            # 10. Save cookies
            self._save_cookies()
            print("\n  Login successful! Cookies saved. Won't need OTP again.\n")
            self._logged_in = True
            return True

        except PlaywrightTimeout as exc:
            log.error(f"[IndiaMart] Login timeout: {exc}")
            import traceback; traceback.print_exc()
            page.wait_for_timeout(5000)
            return False
        except Exception as exc:
            log.error(f"[IndiaMart] Login error: {exc}")
            import traceback; traceback.print_exc()
            page.wait_for_timeout(5000)
            return False

    def _verify_login(self) -> bool:
        """Return True if the current page indicates a successful login."""
        try:
            url = self._page.url.lower()
            content = self._page.content().lower()
            # Successful login redirects away from /login and shows account indicators
            not_on_login = "buyer.indiamart.com/login" not in url
            has_account  = any(
                kw in content
                for kw in ["logout", "my-account", "myaccount", "sign out",
                            "signout", "hi ", "dashboard", "my orders"]
            )
            return not_on_login or has_account
        except Exception:
            return False

    def _save_cookies(self) -> None:
        cookies = self._context.cookies()
        config.COOKIES_PATH.write_text(
            json.dumps(cookies, indent=2),
            encoding="utf-8",
        )
        log.info(f"Cookies saved: {config.COOKIES_PATH}")

    def _load_cookies(self) -> None:
        cookies = json.loads(config.COOKIES_PATH.read_text(encoding="utf-8"))
        self._context.add_cookies(cookies)
        log.debug(f"Loaded {len(cookies)} cookies from {config.COOKIES_PATH}")

    # ------------------------------------------------------------------
    # Private: scraping helpers
    # ------------------------------------------------------------------

    def _scrape_page(self, query: str, page_num: int) -> list[dict]:
        """
        Scrape one page of dir.indiamart.com results for a query.

        Card structure (confirmed via DOM inspection):
          Outer: div[id^="LST"]  with data-city/state/locality/rating attrs
          Company name : div.companyname a
          Product title: div.producttitle a.cardlinks
          Phone button : div.callNowButton button  or  button.contactsupplier
          Company URL  : div.companyname a href
        """
        page = self._page
        url = _SEARCH_URL.format(query=_url_encode(query))
        if page_num > 1:
            url += f"&pagenum={page_num}"

        try:
            log.info(f"[IndiaMart] Page {page_num}: {url}")
            page.goto(url, timeout=_PAGE_TIMEOUT, wait_until="domcontentloaded")
            _human_pause(1.5, 3)

            if "login" in page.url.lower():
                raise _SessionExpiredError("Redirected to login page")

            if self._captcha_detected():
                self._handle_captcha()

            _scroll_page(page)

            # Each result card has id="LST1", "LST2", etc.
            cards = page.query_selector_all("div[id^='LST']")
            log.info(f"[IndiaMart] Found {len(cards)} cards on page {page_num}")

            leads: list[dict] = []
            for card in cards:
                lead = self._extract_lead_from_card(card)
                if not lead:
                    continue
                if not rule_filter(lead):
                    continue
                result = score_lead(lead)
                lead["confidence_score"] = round(result["score"], 3)
                lead["lead_temperature"] = result["temperature"]
                leads.append(lead)
                log.log_lead_found(lead["business_name"], "indiamart")
                _human_pause(0.3, 0.8)

            return leads

        except _SessionExpiredError:
            raise
        except PlaywrightTimeout:
            log.warning(f"[IndiaMart] Timeout loading page {page_num} for '{query}'")
            return []
        except Exception as exc:
            log.error(f"[IndiaMart] Error scraping page {page_num}: {exc}")
            return []

    def _extract_lead_from_card(self, card) -> Optional[dict]:
        """
        Extract lead data from a dir.indiamart.com result card.

        City/state/rating come from data-* attributes on the card div itself
        (most reliable -- no text parsing needed).
        """
        try:
            # City + state from data attributes (always present, no parsing)
            city     = card.get_attribute("data-city") or ""
            state    = card.get_attribute("data-state") or ""
            locality = card.get_attribute("data-locality") or ""
            rating   = card.get_attribute("data-rating") or ""
            disp_id  = card.get_attribute("data-dispid") or ""
            gst_flag = card.get_attribute("data-freesupplierverifiedflag") == "1"

            area = locality or city

            # Company name
            name_el = card.query_selector("div.companyname a, .companyname a")
            name = name_el.inner_text().strip() if name_el else ""
            if not name:
                return None

            # Product / description
            prod_el = card.query_selector("div.producttitle a.cardlinks")
            description = prod_el.inner_text().strip() if prod_el else ""

            # Company IndiaMart URL
            indiamart_url = ""
            if name_el:
                href = name_el.get_attribute("href") or ""
                indiamart_url = href if href.startswith("http") else _BASE_URL + href

            # Member-since / years on platform
            years_el = card.query_selector(
                "[class*='memberSince'], [class*='member-since'], "
                "[class*='yearTag'], [class*='year']"
            )
            years = years_el.inner_text().strip() if years_el else ""

            # Phone: fast-path (tel: link in card), then HTTP fallback
            phone = self._get_phone_from_card(card)
            if not phone and indiamart_url:
                phone = self._get_phone_via_http(indiamart_url)

            full_address = ", ".join(filter(None, [locality, city, state]))

            return {
                "business_name":     name,
                "phone":             phone,
                "whatsapp":          phone,
                "city":              city,
                "area_market":       area,
                "full_address":      full_address,
                "business_type":     _infer_business_type("", description),
                "products_sold":     description,
                "source":            "indiamart",
                "rating":            rating,
                "review_count":      "",
                "years_on_platform": years,
                "gst_verified":      gst_flag,
                "trust_seal":        False,
                "website":           "",
                "indiamart_url":     indiamart_url,
                "confidence_score":  "",
                "lead_temperature":  "",
                "date_added":        datetime.now().strftime("%Y-%m-%d"),
                "description":       description,
                "category":          description,
            }

        except Exception as exc:
            log.debug(f"[IndiaMart] Card extraction error: {exc}")
            return None

    def _extract_lead_from_card_OLD(self, card) -> Optional[dict]:
        """
        Extract all data from a supplier card element.

        Args:
            card: Playwright ElementHandle for a supplier card.

        Returns:
            Lead dict or None if extraction fails.
        """
        try:
            # Company name
            name_el = card.query_selector(
                "h2 a, .companyname, a.compLink, "
                "[class*='company-name'], [class*='companyName']"
            )
            name = name_el.inner_text().strip() if name_el else ""
            if not name:
                return None

            # Description / product tags
            desc_el = card.query_selector(
                ".product-description, .prd-name, "
                "[class*='description'], [class*='product-name']"
            )
            description = desc_el.inner_text().strip() if desc_el else ""

            # Location / city
            loc_el = card.query_selector(
                ".locationCont, .location, "
                "[class*='location'], [class*='city']"
            )
            location_text = loc_el.inner_text().strip() if loc_el else ""
            city, area = _parse_location(location_text)

            # Category
            cat_el = card.query_selector(
                ".catLink, [class*='category']"
            )
            category = cat_el.inner_text().strip() if cat_el else ""

            # Rating
            rating_el = card.query_selector("[class*='rating'], .rating")
            rating = ""
            if rating_el:
                rating_text = rating_el.inner_text().strip()
                rating = _extract_number(rating_text)

            # Years on platform
            years_el = card.query_selector("[class*='year'], .yearTag")
            years = years_el.inner_text().strip() if years_el else ""

            # GST / TrustSEAL
            gst_el = card.query_selector(
                "[class*='gst'], [alt*='GST'], "
                "img[src*='gst'], [class*='verified']"
            )
            gst_verified = bool(gst_el)
            trust_el = card.query_selector(
                "[class*='trust'], [alt*='Trust'], img[src*='trust']"
            )
            trust_seal = bool(trust_el)

            # IndiaMart URL
            link_el = card.query_selector("h2 a, a.compLink")
            indiamart_url = ""
            if link_el:
                href = link_el.get_attribute("href") or ""
                indiamart_url = href if href.startswith("http") else _BASE_URL + href

            # Phone -- try clicking "View Number" button
            phone = self._get_phone_from_card(card)

            return {
                "business_name":    name,
                "phone":            phone,
                "whatsapp":         phone,
                "city":             city,
                "area_market":      area,
                "full_address":     location_text,
                "business_type":    _infer_business_type(category, description),
                "products_sold":    description,
                "source":           "indiamart",
                "rating":           rating,
                "review_count":     "",
                "years_on_platform": years,
                "gst_verified":     gst_verified,
                "trust_seal":       trust_seal,
                "website":          "",
                "indiamart_url":    indiamart_url,
                "confidence_score": "",
                "lead_temperature": "",
                "date_added":       datetime.now().strftime("%Y-%m-%d"),
                "description":      description,
                "category":         category,
            }

        except Exception as exc:
            log.debug(f"[IndiaMart] Card extraction error: {exc}")
            return None

    def _get_phone_from_card(self, card) -> str:
        """
        Attempt to extract a phone number from a result card.

        Fast-path: look for a tel: link (no click needed).
        Slow-path: click the call/contact button and wait briefly.
        Three-layer phone extraction:
          1. tel: link in card HTML (instant)
          2. HTTP fetch of company profile page (fast, no browser nav)
          3. Regex scan of profile page for Indian mobile numbers
        """
        import re as _re
        import requests as _req

        # Layer 1: tel: link already in card HTML
        try:
            tel_el = card.query_selector("a[href^='tel:']")
            if tel_el:
                href = tel_el.get_attribute("href") or ""
                phone = _normalise_phone(href.replace("tel:", ""))
                if len(phone) >= 10:
                    return phone
        except Exception:
            pass

        return ""  # layers 2+3 are done in _get_phone_via_http

    def _get_phone_via_http(self, company_url: str) -> str:
        """
        Fetch the supplier's IndiaMart profile page using browser cookies
        and extract the phone number from the raw HTML.

        This is much faster than browser navigation -- one HTTP request
        (~1-2 s) instead of a full page load + JS rendering (~5-10 s).

        Args:
            company_url: The supplier's IndiaMart company page URL.

        Returns:
            10-digit phone string, or '' if not found.
        """
        import re as _re
        import requests as _req

        if not company_url or not company_url.startswith("http"):
            return ""
        try:
            # Export cookies from Playwright browser session
            cookies = {
                c["name"]: c["value"]
                for c in self._context.cookies()
            }
            resp = _req.get(
                company_url,
                cookies=cookies,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/124.0.0.0 Safari/537.36"
                    ),
                    "Referer": "https://dir.indiamart.com/",
                    "Accept-Language": "en-IN,en;q=0.9",
                },
                timeout=6,
                allow_redirects=True,
            )
            html = resp.text

            # Layer 2: tel: href in company page HTML
            tel_matches = _re.findall(
                r'href=["\']tel:([+\d\s\-()]{8,15})["\']', html
            )
            for raw in tel_matches:
                phone = _normalise_phone(raw)
                if len(phone) == 10:
                    return phone

            # Layer 3: bare Indian mobile number (10 digits, starts 6-9)
            mobile_matches = _re.findall(r'\b([6-9]\d{9})\b', html)
            for raw in mobile_matches:
                phone = _normalise_phone(raw)
                if len(phone) == 10:
                    return phone

        except Exception as exc:
            log.debug(f"HTTP phone lookup failed for {company_url}: {exc}")
        return ""

    # ------------------------------------------------------------------
    # Private: CAPTCHA, browser, rate limiting
    # ------------------------------------------------------------------

    def _captcha_detected(self) -> bool:
        try:
            content = self._page.content().lower()
            return "captcha" in content or "recaptcha" in content
        except Exception:
            return False

    def _handle_captcha(self) -> None:
        print("\n" + "=" * 48)
        print("  CAPTCHA DETECTED!")
        print("  Please solve it in the browser window.")
        print("  Then press Enter here to continue...")
        print("=" * 48)
        input("  Press Enter after solving CAPTCHA > ")
        _human_pause(1, 2)

    def _start_browser(self, headless: bool = False) -> None:
        if self._browser:
            return
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        self._context = self._browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="en-IN",
            timezone_id="Asia/Kolkata",
        )
        self._context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        self._page = self._context.new_page()
        self._page.set_default_timeout(_PAGE_TIMEOUT)


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _human_pause(min_s: float, max_s: float) -> None:
    """Sleep for a random duration to simulate human behavior."""
    time.sleep(random.uniform(min_s, max_s))


def _scroll_page(page: Page) -> None:
    """Slowly scroll down the page to trigger lazy-loaded content."""
    try:
        height = page.evaluate("document.body.scrollHeight")
        steps = random.randint(4, 7)
        for i in range(steps):
            page.evaluate(f"window.scrollTo(0, {int(height * (i+1) / steps)})")
            time.sleep(random.uniform(0.3, 0.8))
    except Exception:
        pass


def _url_encode(s: str) -> str:
    from urllib.parse import quote_plus
    return quote_plus(s)


def _normalise_phone(raw: str) -> str:
    import re
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return digits


def _extract_number(text: str) -> str:
    import re
    m = re.search(r"\d+\.?\d*", text)
    return m.group(0) if m else ""


def _parse_location(text: str) -> tuple[str, str]:
    """Split 'Area, City' or 'City' into (city, area)."""
    from config import CITIES
    parts = [p.strip() for p in text.split(",")]
    city = area = ""
    for part in parts:
        for c in CITIES:
            if c.lower() in part.lower():
                city = c
                break
    if len(parts) >= 2:
        area = parts[0]
    return city, area


def _infer_business_type(category: str, description: str) -> str:
    combined = (category + " " + description).lower()
    if any(w in combined for w in ["wholesale", "wholesaler"]):
        return "Wholesaler"
    if any(w in combined for w in ["distributor"]):
        return "Distributor"
    if any(w in combined for w in ["manufacturer", "exporter"]):
        return "Manufacturer"
    return "Supplier"


class _SessionExpiredError(Exception):
    """Raised when IndiaMart redirects to the login page mid-scrape."""
