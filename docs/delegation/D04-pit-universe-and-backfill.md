# D04: two one-time jobs before the screener can be tested

The screener must be tested on past data before it is trusted with real money. That test
needs two things that only you can start:

| Job | What it is | Your effort | Cost |
|---|---|---|---|
| **A. Price history** | 3 years of minute-by-minute prices for about 200 stocks | Run one command, then wait 2–3 hours | ₹0 |
| **B. Old F&O list** | Which stocks were on NSE's F&O list at each point in the past | Paste one prompt into Gemini, bring back the table | ₹0 |

You can do them in either order.

---

## Job A: download 3 years of price history

**Why:** the test replays the past minute by minute, so it needs the past prices.

**Steps:**

1. Open a terminal in the project folder:
   ```bash
   cd /Users/aloksingh/Projects/TradeAssist
   ```
2. Start the download. `caffeinate -i` keeps the Mac from sleeping while it runs, and
   `data/fo_symbols.txt` holds today's 218 F&O stocks:
   ```bash
   caffeinate -i just with-secrets uv run python scripts/backfill_history.py --years 3 --symbols-file data/fo_symbols.txt
   ```
3. Leave it running. Each month of data prints a line such as `2024-03: 21 trading days written`.
   The whole run takes about 2–3 hours, so an evening or a weekend is best.
4. When it finishes, check it worked. This prints how many trading days were saved (about
   740 for 3 years) and the first and last day:
   ```bash
   uv run python -c "import json; m = json.load(open('data/lake/manifest.json')); print(len(m), 'days,', min(m), 'to', max(m))"
   ```
5. Tell me the line it printed. I'll check the data.

**Good to know:**

- **If it stops** (the Mac sleeps, Wi-Fi drops), run the same command again. Nothing gets
  duplicated or lost.
- **It uses about 1–2 GB of disk,** in `data/lake/` inside the project. This folder is never
  uploaded to GitHub.
- **It needs your Upstox key,** already set up through `just with-secrets`.
- **Stock list:** `data/fo_symbols.txt` was built on 2026-11-28 from NSE's current F&O list.
  It stays on your Mac only (git-ignored).

---

## Job B: get the old F&O list from Gemini

**Why:** the screener only picks from the ~200 stocks on NSE's F&O list. NSE adds and removes
stocks over time, so a test on 2024 data must use the 2024 list. Using today's list would
include stocks that only became big later, and the test results would look better than real
life.

**Steps:**

1. Open Gemini (Deep Research works best), or any fresh AI chat that can browse the web.
2. Copy everything in the box below and paste it in.
3. When it gives you the table, do **one** of these:
   - save it as `fo_universe_history.csv` in the project folder, or
   - paste it here in our chat. It is public market data, so that is fine.
4. I'll check it and load it into the system.

**Prompt to paste:**

> I need the history of which stocks were in NSE India's F&O segment (single-stock futures
> and options), from 1 January 2023 until today.
>
> Use only these sources:
> - NSE's daily F&O bhavcopy archives on `nsearchives.nseindia.com`. A stock is in F&O on a
>   day if stock futures (instrument type STF / FUTSTK) exist for it in that day's file.
>   Monthly snapshots are enough, e.g. the first trading day of each month.
> - NSE circulars announcing stocks added to or excluded from F&O.
> - The public GitHub dataset `aditya-jha/nse-historical-membership`, as a cross-check.
>
> Do not use the NSE website's `/api/` pages.
>
> Output one CSV with exactly these columns:
> `isin,symbol,start_date,end_date,reason,source`
> - One row per continuous period a stock was in F&O.
> - Dates as YYYY-MM-DD. Leave `end_date` empty if the stock is still in F&O.
> - `reason`: added, excluded, renamed, or merged.
> - `source`: the circular number, or the file/URL you used.
> - Use the **ISIN**, because symbols change (e.g. ZOMATO → ETERNAL) but ISINs don't. If a
>   stock was renamed, close the old symbol's row and start a new row with the same ISIN.
> - If you couldn't confirm a row from an NSE source, write `UNVERIFIED` in `source`.
>
> At the end, list how many stocks are in F&O on today's date, so the list can be checked.

**What I'll check when you bring it back:**

- **Today's count:** it should be close to the current official list of about 220 stocks.
- **Table shape:** no gaps, overlapping periods or duplicate rows.
- **`UNVERIFIED` rows:** these get flagged for a second look.
- **Days the list doesn't cover:** a past day the list can't account for is skipped in
  testing, never filled in with today's list.

---

## After both jobs

Tell me when both are done. Next comes the screener's validation test (Phase 6 tooling): does
it pick better stocks than simply choosing the most-traded ones? It has to pass that before
any paper trading relies on it.
