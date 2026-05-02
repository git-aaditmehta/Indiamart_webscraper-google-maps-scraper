# DadLeadsAgent

An automated lead-generation agent that scrapes wholesale hair accessories suppliers from **IndiaMart** and **Google Maps**, filters out irrelevant businesses, scores each lead by purchase likelihood, deduplicates, and writes phone-number-only leads directly into a **Google Sheet** — color-coded by quality.

Built to find bulk buyers of imitation hair accessories (clips, bands, scrunchies, clutchers, etc.) across Indian cities.

---

## What It Does

1. **IndiaMart scraping** — Uses a real headed Chromium browser (Playwright) to log in via OTP, then searches 600 queries across 10 cities and 10 wholesale markets. Extracts business name, phone, city, area, address, rating, and IndiaMart profile URL from every result card.
2. **Google Maps scraping** — Uses the Google Places API (Text Search + Place Details) to find the same businesses via a different data source, capturing phone, address, rating, review count, and website.
3. **Filtering** — Immediately discards salons, wig sellers, hair clinics, luxury boutiques, and any business that would never buy wholesale accessories in bulk.
4. **Scoring** — Every lead gets a confidence score (0–1) and a temperature label (HOT / WARM / COLD) based on wholesale signals, product keywords, wholesale market location, bulk signals, rating, and phone availability.
5. **Deduplication** — Cross-checks against every phone already in the Google Sheet and the local CSV backup so no duplicate is ever written.
6. **Output** — Leads with a phone number go into Google Sheets (color-coded). Every lead (with or without phone) goes into a local CSV backup. The sheet has two manual columns (Status, Notes) for your own tracking.
7. **Checkpoint / Resume** — Progress is saved after every query. If the run is interrupted for any reason, just run the same command again and it picks up exactly where it stopped.

---

## Project Structure

```
DadLeadsAgent/
│
├── main.py                  # Entry point — orchestrates the full pipeline
├── config.py                # All settings, env vars, city/keyword lists
├── requirements.txt         # Python dependencies
├── .env                     # Your secrets (NOT committed to git)
├── .gitignore
│
├── scrapers/
│   ├── indiamart.py         # Playwright browser scraper for IndiaMart
│   └── google_maps.py       # Google Places API scraper
│
├── processors/
│   ├── filter.py            # Negative-keyword filter (removes salons, etc.)
│   ├── scorer.py            # Confidence scoring (HOT / WARM / COLD)
│   └── deduplicator.py      # Phone-based deduplication across sources
│
├── output/
│   ├── sheets.py            # Google Sheets writer (OAuth2, color-coded rows)
│   └── backup.py            # Local CSV backup writer
│
├── utils/
│   ├── checkpoint.py        # Save/load progress for crash-safe resume
│   ├── queries.py           # Generates all search query combinations
│   └── logger.py            # Colored console + file logging
│
├── data/                    # Runtime data (gitignored)
│   ├── checkpoint.json      # Current progress
│   └── leads_backup.csv     # All leads ever found (CSV backup)
│
├── logs/                    # Log files (gitignored)
│   ├── session.log
│   ├── progress.log
│   └── errors.log
│
└── docs/
    ├── PROJECT_STATUS.md
    ├── RESUME_GUIDE.md
    └── ERROR_GUIDE.md
```

---

## Prerequisites

- Python 3.11 or 3.12
- A Google account with access to Google Cloud Console
- An IndiaMart account (the phone number you registered with)
- A Google Sheet you own (just create a blank one)

---

## Installation

### 1. Clone the repo

```bash
git clone https://github.com/YOUR_USERNAME/DadLeadsAgent.git
cd DadLeadsAgent
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Mac / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Playwright browsers (one-time)

```bash
playwright install chromium
```

---

## Configuration

### Step 1 — Create your `.env` file

Copy the template below and save it as `.env` in the project root. Fill in your own values.

```env
# ============================================
# GOOGLE PLACES API
# ============================================
GOOGLE_PLACES_API_KEY=your_google_places_api_key_here

# ============================================
# GOOGLE SHEET
# ============================================
# Open your Google Sheet and copy the long ID from the URL:
# https://docs.google.com/spreadsheets/d/THIS_PART_IS_THE_ID/edit
GOOGLE_SHEET_ID=your_google_sheet_id_here

# ============================================
# GOOGLE OAUTH (OAuth2 credentials file)
# ============================================
GOOGLE_CREDENTIALS_FILE=credentials.json
GOOGLE_TOKEN_FILE=token.json

# ============================================
# INDIAMART (OTP login — no password needed)
# ============================================
# Your IndiaMart-registered mobile number (no +91, no spaces)
INDIAMART_PHONE=9876543210

# ============================================
# SCRAPING SETTINGS (safe defaults — leave as is)
# ============================================
MIN_DELAY_SECONDS=3
MAX_DELAY_SECONDS=7
MAX_RETRIES=3
BATCH_SIZE=100

# ============================================
# PROJECT SETTINGS
# ============================================
PROJECT_NAME=DadLeadsAgent
LOG_LEVEL=DEBUG
CHECKPOINT_FILE=checkpoint.json
PROGRESS_LOG=progress.log
ERROR_LOG=errors.log
BACKUP_CSV=leads_backup.csv
```

---

### Step 2 — Get a Google Places API Key

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or use an existing one)
3. Go to **APIs & Services → Library**
4. Enable **Places API**
5. Go to **APIs & Services → Credentials → Create Credentials → API Key**
6. Copy the key and paste it as `GOOGLE_PLACES_API_KEY` in your `.env`

> **Cost note:** Google Places API is paid. Text Search costs ~$32/1000 requests and Place Details costs ~$17/1000 requests. Google gives $200 free credit per month, which covers roughly 3,000–5,000 queries.

---

### Step 3 — Set Up Google OAuth2 (for Google Sheets access)

1. In Google Cloud Console, go to **APIs & Services → Library**
2. Enable **Google Sheets API** and **Google Drive API**
3. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**
4. Choose **Desktop app**, give it any name, click Create
5. Click **Download JSON** — rename the file to `credentials.json`
6. Place `credentials.json` in the project root folder

**First run only:** A browser window will open asking you to sign in with your Google account and allow access. After you approve, a `token.json` file is saved and you won't need to do this again.

---

### Step 4 — Create Your Google Sheet

1. Go to [Google Sheets](https://sheets.google.com) and create a blank sheet
2. Copy the Sheet ID from the URL (the long string between `/d/` and `/edit`)
3. Paste it as `GOOGLE_SHEET_ID` in your `.env`

The agent will automatically create the header row with 18 columns on first run.

---

## Running the Agent

### Full run (IndiaMart + Google Maps — recommended)

```bash
python main.py
```

This runs Phase 1 (IndiaMart, ~600 queries) then automatically continues to Phase 2 (Google Maps). Expect this to take several hours for a full run.

### IndiaMart only

```bash
python main.py --indiamart-only
```

### Google Maps only

```bash
python main.py --maps-only
```

### Quick test (3 queries per source, uses a test sheet tab)

```bash
python main.py --test
```

### Reset and start fresh (deletes checkpoint)

```bash
python main.py --reset
```

> **Warning:** `--reset` deletes `data/checkpoint.json` and starts from scratch. Do not use this to resume — just run `python main.py` without any flags.

---

## Resuming After an Interruption

If VS Code closes, your PC restarts, or you press Ctrl+C — just run:

```bash
python main.py
```

The agent reads `data/checkpoint.json`, sees which queries were already completed, skips them, and continues from where it stopped. No leads are re-scraped. No data is lost.

**Current checkpoint status example:**
- 13 of 600 queries completed → next run continues from query 14
- Completed query list is stored in `checkpoint.json` under `completed_queries`

---

## IndiaMart Login (OTP)

IndiaMart uses OTP-based login. Here is what happens on first run:

1. A real Chromium browser window opens automatically
2. The agent fills in your phone number and clicks "Send OTP"
3. The terminal prints: `Enter OTP:`
4. Check your phone, type the 4-digit OTP into the terminal, press Enter
5. The agent fills the OTP in the browser and logs in
6. Session cookies are saved to `cookies.json` — **you won't need to enter OTP again** for future runs unless the session expires (typically 7–14 days)

If you see the browser redirect back to the login page mid-run, your session has expired. Delete `cookies.json` and run again to re-authenticate.

---

## Google Sheet Layout

The sheet has 18 columns (A through R):

| Column | Field | Filled by |
|--------|-------|-----------|
| A | Business Name | Agent |
| B | Phone Number | Agent |
| C | WhatsApp | Agent (same as phone) |
| D | City | Agent |
| E | Area / Market | Agent |
| F | Full Address | Agent |
| G | Business Type | Agent |
| H | Products Sold | Agent |
| I | Source | Agent (indiamart / google_maps) |
| J | Rating | Agent |
| K | Review Count | Agent |
| L | Website | Agent |
| M | IndiaMart/Maps URL | Agent |
| N | Confidence Score | Agent (0.0 – 1.0) |
| O | Lead Temperature | Agent (HOT / WARM / COLD) |
| P | Date Added | Agent |
| Q | Status | **You fill this** |
| R | Notes | **You fill this** |

### Row Colors

| Color | Meaning |
|-------|---------|
| Green | HOT lead (score ≥ 0.80) — strong wholesale buyer signal |
| Yellow | WARM lead (score ≥ 0.60) — likely buyer |
| White | COLD lead (score < 0.60) — possible buyer, review manually |

Only leads with a captured phone number are written to the sheet. Leads without a phone number are saved to the CSV backup only.

---

## Scoring System

Each lead is scored 0.0–1.0 based on these rules:

| Signal | Points |
|--------|--------|
| "wholesale" / "wholesaler" in name or description | +0.30 |
| "supplier" / "distributor" / "manufacturer" / "exporter" | +0.20 |
| Product keyword match (hair clips, scrunchies, etc.) | +0.20 |
| Located in a known wholesale market (Crawford Market, etc.) | +0.15 |
| "bulk" / "bulk order" / "bulk supply" | +0.10 |
| Has a phone number | +0.05 |
| Rating > 4.0 | +0.05 |
| "retail only" / "single piece" / "no wholesale" | −0.30 |
| "luxury" / "designer label" / "high-end boutique" | −0.20 |

---

## Filter System

These keywords cause a lead to be **immediately discarded** before scoring:

`wig`, `wigs`, `hair extension`, `extensions`, `salon`, `saloon`, `spa`, `parlour`, `parlor`, `hair treatment`, `hair transplant`, `hair clinic`, `human hair`, `remy hair`, `keratin`, `rebonding`, `luxury boutique`, `designer only`, `bridal studio`

---

## Search Coverage

### Cities
Mumbai, Delhi, Surat, Jaipur, Bangalore, Hyderabad, Ahmedabad, Kolkata, Chennai, Pune

### Wholesale Markets (priority targets)
Crawford Market Mumbai, Masjid Bunder Mumbai, Bhuleshwar Mumbai, Dadar Mumbai, Sadar Bazaar Delhi, Karol Bagh Delhi, Chickpet Bangalore, Begum Bazaar Hyderabad, Johri Bazaar Jaipur, Ratanpole Ahmedabad

### Product Keywords Searched
hair clips, hair rubber bands, scrunchies, kids hair accessories, hair bands, clutcher, hair pins, baby hair clips, hair claw clips, tic tac clips, snap clips, decorative hair bands, fancy hair accessories, imitation hair accessories, bulk hair accessories, ladies hair accessories

---

## Pipeline Flow

```
python main.py
      │
      ├─ Load .env + validate config
      ├─ Load checkpoint (or create fresh)
      ├─ Generate 600 IndiaMart queries + Maps queries
      ├─ Connect to Google Sheets (OAuth2)
      ├─ Load existing phone numbers (dedup pool)
      │
      ├── PHASE 1: IndiaMart (~600 queries)
      │     ├─ Open Chromium browser
      │     ├─ Load cookies.json (or OTP login)
      │     └─ For each query:
      │           ├─ Skip if already done (checkpoint)
      │           ├─ Scrape 3 pages of results
      │           ├─ Extract leads from cards
      │           ├─ Fetch phone via HTTP if not in card
      │           ├─ rule_filter() → discard irrelevant
      │           ├─ score_lead() → confidence + temperature
      │           ├─ Add to batch
      │           ├─ Every 100 leads → flush_batch()
      │           └─ Mark query complete in checkpoint
      │
      ├── PHASE 2: Google Maps (same query count)
      │     └─ For each query:
      │           ├─ Skip if already done (checkpoint)
      │           ├─ Text Search API → place_ids
      │           ├─ Place Details API → full data
      │           ├─ rule_filter() + score_lead()
      │           ├─ Add to batch
      │           └─ Mark query complete in checkpoint
      │
      └── flush_batch() on completion
            ├─ Deduplicate by phone
            ├─ CSV backup ← ALL unique leads
            └─ Google Sheet ← only leads WITH phone number
```

---

## Data Files (gitignored — never committed)

| File | Purpose |
|------|---------|
| `.env` | API keys and secrets |
| `credentials.json` | Google OAuth2 client credentials |
| `token.json` | Google OAuth2 access token (auto-refreshed) |
| `cookies.json` | IndiaMart browser session cookies |
| `data/checkpoint.json` | Scraping progress for resume |
| `data/leads_backup.csv` | Full backup of every lead found |
| `logs/session.log` | Full session log |
| `logs/progress.log` | Query-by-query progress log |
| `logs/errors.log` | Errors only |

---

## Troubleshooting

### "MISSING ENV VARIABLE" on startup
Open `.env` and make sure the variable is set with no extra spaces or quotes.

### Google Sheet not found
Double-check `GOOGLE_SHEET_ID` in `.env`. It's the long string from the Sheet URL, not the sheet name.

### IndiaMart cookies expired (redirected to login mid-run)
Delete `cookies.json` from the project folder and run again. You'll be asked for OTP once, then cookies are re-saved.

### Google Maps API 429 / quota exceeded
The agent waits 60 seconds and retries automatically. If it keeps failing, check your quota in Google Cloud Console under **APIs & Services → Quotas**.

### Sheets not writing / authentication error
Delete `token.json` and run again. A browser window will open to re-authenticate with Google.

### Very few phone numbers captured from IndiaMart
IndiaMart shows phone numbers only after login. If `cookies.json` is valid but phones are empty, the session may have partially expired. Delete `cookies.json` and re-login via OTP.

### Agent keeps re-scraping the same queries
This means `checkpoint.json` was deleted or reset. The checkpoint is what enables resume — don't delete `data/` while a run is in progress.

---

## Dependencies

| Package | Purpose |
|---------|---------|
| `playwright` | Headed browser automation for IndiaMart |
| `requests` | HTTP requests for Google Maps API + phone fetching |
| `gspread` | Google Sheets read/write |
| `google-auth-oauthlib` | Google OAuth2 authentication flow |
| `google-auth` | Google credential management |
| `python-dotenv` | Load `.env` file |
| `tenacity` | Automatic retry with backoff |
| `rapidfuzz` | Fuzzy deduplication (business name similarity) |
| `colorlog` | Colored terminal log output |
| `pandas` | Data manipulation (CSV handling) |
| `lxml` | Fast HTML parsing |

---

## Security Notes

- **Never commit `.env`** — it is gitignored by default
- **Never commit `credentials.json`** or `token.json` — gitignored
- **Never commit `cookies.json`** — contains your active IndiaMart session; gitignored
- If you accidentally expose an API key, revoke it immediately in Google Cloud Console and generate a new one

---

## License

Private project — not for public distribution.
