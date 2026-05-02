# DadLeadsAgent - Resume Guide

## Normal Usage (Most Common)

```
python main.py
```

Agent automatically loads the checkpoint and resumes from where it stopped.

---

## Starting Completely Fresh

```
python main.py --reset
```

Deletes checkpoint, starts from query 1.

---

## If Agent Crashed Mid-Run

1. Check `logs/errors.log` for what failed
2. Check `data/checkpoint.json` for progress
3. Run `python main.py` — resumes automatically

---

## If IndiaMart Session Expired

```
del cookies.json
python main.py
```

Complete the OTP login when the browser opens.

---

## If Google Sheets Auth Expired

```
del token.json
python main.py
```

Authenticate in the browser when prompted.

---

## Run Only One Scraper

```
python main.py --indiamart-only   # skip Google Maps
python main.py --maps-only        # skip IndiaMart
```

---

## Test Run (3 Queries Only)

```
python main.py --test
```

Runs 3 IndiaMart + 3 Google Maps queries to verify everything works.

---

## Check What's in the Checkpoint

```python
import json
data = json.load(open("data/checkpoint.json"))
print(f"Completed: {data['queries_completed']}/{data['queries_total']}")
print(f"Leads found: {data['leads_found']}")
print(f"Last step: {data['current_step']}")
```

---

## For Another AI to Resume This Project

1. Read `docs/PROJECT_STATUS.md` first
2. Check which steps are marked complete
3. Run the test for the current incomplete step
4. Fix any failures before proceeding
5. Update `PROJECT_STATUS.md` when each step is done
6. Do not skip any step or its test
