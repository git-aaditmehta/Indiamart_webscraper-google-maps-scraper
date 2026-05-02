# DadLeadsAgent - Error Guide

Every known error, what it means, and how to fix it.

---

## ModuleNotFoundError
**When:** Running any script  
**Fix:** `pip install -r requirements.txt`  
**Then:** `playwright install chromium`

---

## FileNotFoundError: credentials.json
**When:** First run  
**Fix:**  
1. Go to Google Cloud Console → APIs & Services → Credentials  
2. Create Credentials → OAuth client ID → Desktop app  
3. Download JSON → rename to `credentials.json`  
4. Place in project root folder

---

## Token expired / invalid_grant
**When:** Running after a long gap  
**Fix:** Delete `token.json`, run again, re-authenticate in browser

---

## IndiaMart CAPTCHA
**When:** Too many requests too fast  
**Fix:** Solve manually in browser, press Enter in terminal to continue  
**Prevention:** Increase `MIN_DELAY_SECONDS` in `.env`

---

## IndiaMart OTP not arriving
**When:** During login  
**Fix:** Wait 2 minutes, run again (IndiaMart rate limits OTP sends)

---

## IndiaMart session expired mid-run
**When:** Long scraping sessions  
**Fix:** Delete `cookies.json`, run `python main.py` — will re-login via OTP

---

## Google Sheets quota exceeded
**When:** Writing too many rows too fast  
**Fix:** Increase `BATCH_SIZE` in `.env`, wait 60 seconds, retry  
**Or:** Check quota at Google Cloud Console → APIs & Services → Quotas

---

## Playwright browser not found
**When:** First run  
**Fix:** `playwright install chromium`

---

## 429 Too Many Requests (Maps API)
**When:** Too many API calls  
**Fix:** Automatic retry after 60 seconds  
**If persistent:** Check quota in Google Cloud Console → Places API

---

## GOOGLE_PLACES_API_KEY missing
**When:** Startup  
**Fix:** Add to `.env`: `GOOGLE_PLACES_API_KEY=your_key_here`  
**Where to get:** Google Cloud Console → APIs & Services → Credentials

---

## Google Sheets SpreadsheetNotFound
**When:** Connecting to sheet  
**Fix:** Check `GOOGLE_SHEET_ID` in `.env` — copy the full ID from the Sheet URL

---

## IndiaMart shows 0 leads
**When:** After scraping  
**Likely cause:** Search query too narrow, or IndiaMart changed their HTML  
**Fix:** Run `python tests/debug_indiamart_cards.py` to re-check selectors

---

## Checkpoint corrupted
**When:** `json.JSONDecodeError` on startup  
**Fix:** Delete `data/checkpoint.json`, run again (will start fresh)

---

## UnicodeEncodeError in terminal
**When:** Printing special characters on Windows  
**Fix:** Already handled — all output uses ASCII. If it recurs, run:  
`set PYTHONIOENCODING=utf-8` before running the script
