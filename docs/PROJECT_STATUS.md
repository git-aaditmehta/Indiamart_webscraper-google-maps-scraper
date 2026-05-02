# DadLeadsAgent - Project Status

## Last Updated: 2026-05-01
## Current Step: Step 11 - Main Orchestrator (COMPLETE, awaiting final test)
## Overall Status: IN_PROGRESS

---

## Completed Steps

- [x] Step 1:  Project Foundation (requirements.txt, config.py, directory structure)
- [x] Step 2:  Logging System (utils/logger.py)
- [x] Step 3:  Checkpoint System (utils/checkpoint.py)
- [x] Step 4:  Query Generator (utils/queries.py) — 240 IndiaMart + 240 Maps queries
- [x] Step 5:  Filter + Scorer (processors/filter.py, processors/scorer.py)
- [x] Step 6:  Deduplicator (processors/deduplicator.py)
- [x] Step 7:  Google Sheets Output (output/sheets.py) — OAuth working, color coding
- [x] Step 8:  CSV Backup (output/backup.py)
- [x] Step 9:  Google Maps Scraper (scrapers/google_maps.py) — API live
- [x] Step 10: IndiaMart Scraper (scrapers/indiamart.py) — login working
- [x] Step 11: Main Orchestrator (main.py)
- [ ] Step 12: Full Integration Test

---

## Module Status

| Module                    | Status   | Last Tested | Notes                                      |
|---------------------------|----------|-------------|--------------------------------------------|
| config.py                 | COMPLETE | 2026-05-01  | All env vars load, validates on startup    |
| utils/logger.py           | COMPLETE | 2026-05-01  | 3 log files, colored terminal              |
| utils/checkpoint.py       | COMPLETE | 2026-05-01  | Crash-resume verified                      |
| utils/queries.py          | COMPLETE | 2026-05-01  | 240 queries, priority first                |
| processors/filter.py      | COMPLETE | 2026-05-01  | Negative keyword filter                    |
| processors/scorer.py      | COMPLETE | 2026-05-01  | 0.0-1.0 scoring, HOT/WARM/COLD             |
| processors/deduplicator.py| COMPLETE | 2026-05-01  | 3-layer: phone, fuzzy name, address        |
| output/sheets.py          | COMPLETE | 2026-05-01  | OAuth, batch write, color coding           |
| output/backup.py          | COMPLETE | 2026-05-01  | Append-mode CSV, daily backup              |
| scrapers/google_maps.py   | COMPLETE | 2026-05-01  | Live API, filter applied                   |
| scrapers/indiamart.py     | COMPLETE | 2026-05-01  | OTP login works, dir.indiamart.com URL     |
| main.py                   | COMPLETE | -           | Full pipeline orchestrator                 |

---

## IndiaMart Scraper Notes

Key findings from DOM inspection:
- Login URL: `https://buyer.indiamart.com/login`
- OTP flow: phone `input[name='mobile']` → `button.nrp-submit-btn` → 4x `input.nrp-otp-input` → `button#submitVerify`
- IndiaMart auto-submits OTP on 4th digit (no verify click needed)
- Search URL: `https://dir.indiamart.com/search.mp?ss={query}` (www.indiamart.com returns 404)
- Card selector: `div[id^="LST"]` (each result has id="LST1", "LST2", etc.)
- Data attributes on card div: `data-city`, `data-state`, `data-locality`, `data-rating`
- Company name: `div.companyname a`
- Product: `div.producttitle a.cardlinks`
- Phone button: `button.contactsupplier` / `div.callNowButton button`

---

## Environment Setup

| Variable                | Set | Verified |
|-------------------------|-----|----------|
| GOOGLE_PLACES_API_KEY   | Yes | Yes      |
| GOOGLE_SHEET_ID         | Yes | Yes      |
| INDIAMART_PHONE         | Yes | Yes      |
| GOOGLE_CREDENTIALS_FILE | Yes | Yes      |
| GOOGLE_TOKEN_FILE       | Yes | Yes      |
| MIN_DELAY_SECONDS       | Yes | Yes      |
| MAX_DELAY_SECONDS       | Yes | Yes      |
| MAX_RETRIES             | Yes | Yes      |
| BATCH_SIZE              | Yes | Yes      |
| credentials.json        | Yes | Yes      |
| token.json              | Yes | Yes (auto-generated) |
| cookies.json            | Yes | Yes (auto-generated) |

---

## Known Issues

- Google Maps leads score low because business descriptions on Maps rarely use "wholesale" keywords. The scorer should be tuned to give partial credit when the search query itself contains "wholesaler".
- IndiaMart phone numbers may not be accessible in buyer account mode — `contactsupplier` button may require a seller account. Leads are still captured with name, location, and product info.

---

## Resume Instructions

If agent stopped mid-run:
1. Check `docs/PROJECT_STATUS.md` (this file)
2. Check `data/checkpoint.json` for scraping progress
3. Check `logs/errors.log` for failures
4. Run: `python main.py` — auto-resumes from checkpoint

For Step 12 (Integration Test):
- Run: `python main.py --test`
- Verify leads appear in Google Sheet
- Check `logs/errors.log` is clean
- Check `data/leads_backup.csv` has data
