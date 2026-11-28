# Phase 1 Research — Chunk 1A-bis: compliant sources for website-only datasets

> **Provenance:** research output for the 1A-bis addendum in `docs/research-prompts/phase-1-ingestion-rag.md`, pasted into the Claude session on 2026-11-28 and saved here as received. Markdown link artefacts from the paste are kept.
> **Outcome:** this settles decision D15 (see `docs/IMPLEMENTATION_PLAN.md` → §4 and Phase 1.1).

---

## 1. Summary table

| Dataset | Best compliant source | URL/endpoint | Publish time IST | Cost | Terms OK? (quote) | Confidence |
| --- | --- | --- | --- | --- | --- | --- |
| **Q1. Results / Board-Meeting Calendar** | NSE official RSS (`Board_Meetings.xml` + `Online_announcements.xml`) + BSE official RSS (`BoardMeetingsFeed.xml`) | `https://nsearchives.nseindia.com/content/RSS/Board_Meetings.xml`<br>`https://beta.bseindia.com/Data/XML/BoardMeetingsFeed.xml` | Real-time on filing (≥2 working days pre-meeting per SEBI Reg 29) | ₹0/mo | **YES** (official RSS). BSE: *"Once subscribed, your feed reader will automatically retrieve and display the latest updates"*. NSE RSS exact clause: UNVERIFIED. | High (feeds verified Nov 2026; exact XML body tags UNVERIFIED) |
| **Q2. FII/DII Provisional Cash Flows** | Upstox Developer API (Standard Plan) | `GET https://api.upstox.com/v2/market/fii?data_type=NSE_EQ\|CASH&interval=1D`<br>`GET https://api.upstox.com/v2/market/dii?data_type=NSE_EQ\|CASH&interval=1D` | Evening post-market (NSE provisional typically 19:00–20:00 IST; Upstox exact lag UNVERIFIED) | ₹0/mo (*"standard plan costs nothing"*) | **YES** (broker API under account terms; exact Upstox ToS prose UNVERIFIED). | High (live since May 11, 2026; history from Apr 1, 2026) |
| **Q3. Pre-Open IEP, Final Qty, Buy/Sell Qty** | Upstox Developer API V3 (REST Full Quotes V3 + WebSocket V3) | `GET https://api.upstox.com/v3/market-quote/quotes`<br>WebSocket Market Data Feed V3 (`wss:`) | Live 09:00–09:15 IST (matching 09:10–09:12 IST effective Sep 7, 2026) | ₹0/mo (Standard plan: 500 keys/REST call, 2,000 keys WS `full`) | **YES** (official broker API under Standard plan terms). | High (CAS/Pre-Open fields documented Sep 4, 2026) |
| **Q4. Corporate Announcements Catch-Up** | **NO compliant archival source** (mitigate via ₹0 cloud cron polling NSE/BSE RSS) | Live RSS only: `https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml` | Continuous (short rolling buffer only; exact window UNVERIFIED) | ₹0/mo (RSS + free-tier cron/worker) | **YES** for live RSS polling; **NO** compliant historical dump. | High (no `nsearchives` daily archive found) |
| **Q5. XBRL Financial Results** | **NO verified compliant discovery index** (files live on `nsearchives`, but URLs use opaque IDs) | Files: `https://nsearchives.nseindia.com/corporate/xbrl/INDAS_<id1>_<id2>_<timestamp>[_WEB].xml`<br>RSS: `https://nsearchives.nseindia.com/content/RSS/Financial_Results.xml` | Continuous on filing (RSS held only 3 items on Nov 10, 2026) | ₹0/mo | **YES** for `nsearchives` RSS/files; whether RSS `<link>` points to `.xml` vs `.pdf` is UNVERIFIED. | Medium (URL pattern verified; RSS-to-XBRL link UNVERIFIED) |
| **Q6. BSE Alternative** | BSE Official RSS feeds ONLY (**do NOT use `api.bseindia.com`**) | `https://www.bseindia.com/data/xml/announcements.xml`<br>`https://beta.bseindia.com/Data/XML/BoardMeetingsFeed.xml`<br>`https://www.bseindia.com/Data/XML/FinancialResultsFeed.aspx` | *"updated as soon as new information is published on www.bseindia.com"* | ₹0/mo | **RSS: YES** (quoted above). **`api.bseindia.com`: NO** (*"You should not conduct any systematic or automated data collection activities (including scraping, data mining, data extraction and data harvesting)"*). | High (exact BSE policy quote verified) |

---

## 2. Findings per question (Q1–Q6)

### Q1. Results / Board-Meeting Calendar

* **Broker APIs:** None of Upstox, Shoonya, Angel One SmartAPI, FYERS, Dhan, or Zerodha have a verified API endpoint for upcoming board-meeting or results calendars. Upstox's `GET https://api.upstox.com/v2/fundamentals/{isin}/corporate-actions` (₹0/mo, launched May 4, 2026) covers dividends, bonuses, splits, and rights only. Dhan maintains a web page (`dhan.co/stock-events-calendar/upcoming-results/`), not a documented DhanHQ API endpoint (UNVERIFIED). Paid third-party aggregators like DalalOS exist, violating the ₹0 budget.
* **Official RSS feeds (`nsearchives` & BSE):** NSE publishes a dedicated board-meetings RSS feed (`https://nsearchives.nseindia.com/content/RSS/Board_Meetings.xml`, ₹0/mo) among 23 feeds listed on `nseindia.com/rss-feed`. On Nov 10, 2026 it contained 65 items (rolling window). Standard RSS tags `<title>`, `<link>`, `<pubDate>` are confirmed; exact XML child fields for meeting date/purpose are UNVERIFIED. **Fallback:** BSE's official `https://beta.bseindia.com/Data/XML/BoardMeetingsFeed.xml` (₹0/mo).
* **Deriving from Regulation 29 prior intimations (`Online_announcements.xml` + `Board_Meetings.xml`):**
  * **Notice period (updated May 2024):** Under SEBI (LODR) (Amendment) Regulations, 2024 (May 17, 2024), Regulation 29(1)–(2) harmonized prior intimation to **at least 2 working days in advance** (excluding intimation date and meeting date; working days = exchange trading days) for *all* Reg 29(1) items—including financial results `(a)`, buybacks `(b)`, delisting `(c)`, and fund raising `(d)`—replacing the old 5-day results rule.
  * **Wording/fields:** Reg 29(2) mandates the filing *"shall mention the date of such meeting of board of directors"*. Match `Board Meeting Intimation` / `Regulation 29` plus agenda keywords (`financial results`, `fund raising`, `QIP`, `preferential`, `rights`, `buyback`) in RSS `<title>`/summary (or linked `nsearchives.nseindia.com/corporate/*.pdf`), and persist daily into a local DB.
  * **Failure modes:** (1) Short rolling RSS window (65 items in `Board_Meetings.xml`) drops intimations during downtime; (2) postponements/adjournments trigger fresh Reg 29 intimations—stale dates persist unless overwritten; (3) date-extraction regex confuses quarter-end dates (e.g., *"Half Year Ended 30th September 2026"*) with the meeting date; (4) Reg 29 gives meeting *date*, not intraday vs post-close release time (Reg 30 allows disclosure up to 30 min post-meeting); (5) schemes of arrangement or non-Reg 29 matters bypass prior intimation.

### Q2. FII/DII Provisional Cash-Market Flows

* **Best compliant source — Upstox Developer API (₹0/mo):** Launched May 11, 2026:
  * FII: `GET https://api.upstox.com/v2/market/fii?data_type=NSE_EQ|CASH&interval=1D` (also supports `NSE_FO|INDEX_FUTURES`, `STOCK_FUTURES`, `INDEX_OPTIONS`, `STOCK_OPTIONS`).
  * DII: `GET https://api.upstox.com/v2/market/dii?data_type=NSE_EQ|CASH&interval=1D` (`NSE_EQ|CASH` only).
  * **Fields:** `data[key][].time_stamp` (Unix ms), `buy_amount` (INR), `sell_amount` (INR); divide by $10^7$ for ₹ crore and compute `net = buy_amount - sell_amount`. Up to 30 trading days/call; history starts April 1, 2026. Supports 1-year read-only Analytics Token. Exact evening publish time IST and whether Upstox mirrors NSE provisional vs NSDL final: UNVERIFIED.
* **`nsearchives` & RSS:** No `nsearchives` file or RSS feed exists for cash-market FII/DII flows (`nsearchives.nseindia.com/content/fo/fii_stats_<DD-Mon-YYYY>.xls` is F&O derivatives only).
* **Fallback — NSDL FPI & DII Portal (₹0/mo):**
  * **URLs:** FPI latest: `https://www.fpi.nsdl.co.in/Reports/Latest.aspx` (also `/web/latest.aspx`); DII latest: `https://www.fpi.nsdl.co.in/web/Users/DIIGenerateReport.aspx?Rep=L`; directory: `https://www.fpi.nsdl.co.in/Reports/ReportsListing.aspx`.
  * **Publish time IST:** Exact clock time UNVERIFIED; published on T+1 for *"trades conducted by FIIs/FPIs on and up to the previous trading day(s)"* (on Nov 28, 2026, FPI showed `27-Nov-2026`, while DII showed `26-Nov-2026`).
  * **Terms:** `https://www.fpi.nsdl.co.in/TermsAndCondition.html` (© 2014) is a mislinked legacy shareholder e-voting boilerplate (*"Illegal or improper use of FPI system of NSDL shall render the User liable..."*) with no explicit scraping ban or automation grant for statistical reports—compliance for automated HTML fetching is UNVERIFIED.
  * **Differences vs NSE provisional:** (1) NSDL FPI is **custodian-confirmed final data** across NSE/BSE/MSEI, whereas NSE is T-day **provisional trading-member data**; (2) NSDL lags to T+1 (DII lagged T+2 on Nov 28); (3) NSDL splits `Stock Exchange` vs primary-market/other routes and includes Debt/Hybrid, causing frequent numeric divergence from NSE provisional figures. CDSL automated FPI endpoint: UNVERIFIED.

### Q3. Pre-Open Equilibrium (IEP), Final Quantity, Total Buy/Sell Quantity (09:00–09:15)

Effective September 7, 2026, NSE pre-open runs 09:00–09:05 (limit+market), 09:05–random close 09:08–09:10 (limit only), 09:10–09:12 (matching), and 09:12–09:15 (buffer).

* **Best compliant source — Upstox Developer API V3 (₹0/mo on Standard plan):** Explicitly upgraded Sep 4, 2026 for Pre-Open & Closing Auction Session (CAS):
  * **REST:** `GET https://api.upstox.com/v3/market-quote/quotes?instrument_key=...` (up to **500 instruments/request**; all ~200 F&O stocks fit in 1 call; 50 req/sec). **Fields:** `indicative_equilibrium_price` (IEP), `indicative_equilibrium_quantity` (IEQ / matched final qty), `indicative_imbalance_quantity_total`, `indicative_imbalance_quantity_market`, `reference_price`; `total_buy_quantity` (verified in Full Market Quotes docs; `total_sell_quantity` exact V3 key during pre-open: UNVERIFIED—verify via live test). Docs: `https://upstox.com/developer/api-documentation/get-full-market-quote-v3/`.
  * **WebSocket:** Market Data Feed V3 (Standard plan: 2 connections, up to 2,000 keys in `full` mode, 5,000 in `ltpc`). **Fields:** `iep` / `ltpc.iep`, `ieq`, `iiqTotal`, `rp`, and `marketInfo.preOpenSessionStatus.status` (`PRE_OPEN_START`, `PRE_OPEN_M_END`, `PRE_OPEN_END`) to detect exact match completion. Docs: `https://upstox.com/developer/api-documentation/v3/get-market-data-feed/`.
* **Other brokers (status & cost):**
  * **Angel One SmartAPI (₹0/mo):** Market Data API (`https://smartapi.angelbroking.com/docs/MarketData`) exposes `totBuyQuan` and `totSellQuan` and added `referenceLimitPrice` / `is_cas_enabled` (`https://smartapi.angelone.in/docs/CASDoc`, Aug 2026). Dedicated pre-open `iep`/matched-qty fields during 09:00–09:15: UNVERIFIED.
  * **Shoonya/Finvasia (₹0/mo):** Free quote/single-WebSocket feed with LTP, OHLC, volume, 5-level depth, OI; dedicated pre-open IEP/IEQ fields: UNVERIFIED.
  * **FYERS API v3 (₹0/mo):** Dedicated pre-open IEP/IEQ fields during 09:00–09:15: UNVERIFIED.
  * **DhanHQ v2 (₹499/mo + GST for Data API—exceeds ₹0 budget):** `POST https://api.dhan.co/v2/marketfeed/quote` and `wss://api-feed.dhan.co?version=2`; no dedicated IEP/IEQ fields documented in binary packet specs (UNVERIFIED).
* **`nsearchives` pre-open file:** None verified (NSE's pre-open JSON/CSV is served via prohibited `/api/*`). **Fallback:** Poll Upstox Full Market Quotes V3 once at 09:12:30 IST if WebSocket drops.

### Q4. Corporate Announcements Catch-Up

* **`Online_announcements.xml` depth:** Exact cap/time window is UNVERIFIED. Empirically (Nov 10, 2026), NSE publishes **1,142–1,530 equity announcements/day** (14,045 in Oct 2026), while sibling RSS feeds hold tiny buffers (`InsiderTrading.xml`: 16 items / ~1 hr; `Board_Meetings.xml`: 65; `Corporate_action.xml`: 59; `Financial_Results.xml`: 3). Expect hours—not a weekend—of retention.
* **`nsearchives` daily archive:** **None exists.** Outside prohibited `/api/corporate-announcements`, NSE offers only live RSS feeds and paid licensed data via NSE Data & Analytics Limited.
* **Compliant fallback (₹0/mo):** Run a zero-cost always-on poller (e.g., free-tier cloud cron/worker) polling NSE `Online_announcements.xml` + `Board_Meetings.xml` and BSE `announcements.xml` every 5–10 minutes into durable storage. If a gap still occurs, Upstox's `GET https://api.upstox.com/v2/news?category=instrument_keys&instrument_keys=...` (₹0/mo, 30 keys/call) retains **7 days** of stock-level news headlines as a degraded catch-up layer.

### Q5. XBRL Financial Results

* **Direct `nsearchives` hosting:** XBRL files *do* sit directly on `nsearchives.nseindia.com/corporate/xbrl/` (₹0/mo). Verified URL patterns:
  * Financial results (Ind AS): `https://nsearchives.nseindia.com/corporate/xbrl/INDAS_<id1>_<id2>_<DDMMYYYYHHMMSS>[_WEB].xml` (e.g., `INDAS_96366_914469_11082023010005.xml`, `INDAS_851509_5778_10112022103940_WEB.xml`).
  * Other filings (observed Nov 2026): `SHP_<id>_<timestamp>_WEB.xml`, `REG30_PARA_B_<id>_WebXMLFile_<YYYYMMDD>_<HHMMSSmmm>.xml`, `SAIIM_<id>_WebXMLFile_<YYYYMMDD>_<HHMMSSmmm>.xml`.
* **Discovery problem:** Filenames embed opaque sequence IDs and exact upload timestamps, so URLs cannot be constructed deterministically. Whether `<link>` inside `https://nsearchives.nseindia.com/content/RSS/Financial_Results.xml` (only 3 items observed Nov 10, 2026) points to `/corporate/xbrl/*.xml` or only to PDFs/HTML is UNVERIFIED. `Online_announcements.xml` links to PDF attachments.
* **Fallback (₹0/mo):** Upstox Fundamentals API (`Income Statement`, `Balance Sheet`, `Cash Flow`, `Key Ratios`, ₹0/mo) for post-release structured financials, or parse PDFs linked from `Online_announcements.xml` / BSE `FinancialResultsFeed.aspx`.

### Q6. BSE Alternative (`bseindia.com`)

* **`api.bseindia.com` is PROHIBITED:** BSE's Website Policies (`https://beta.bseindia.com/static/about/website_policy.html`) state verbatim: *"You should not conduct any systematic or automated data collection activities (including scraping, data mining, data extraction and data harvesting)"* and *"BSE specifically prohibits any other use"* beyond permitted viewing. `api.bseindia.com/BseIndiaAPI/api/*` is an unofficial web-frontend backend; calling it programmatically breaches BSE's terms.
* **Official BSE RSS feeds are PERMITTED (₹0/mo):** BSE's RSS page (`https://beta.bseindia.com/rss-feed.html`) explicitly authorizes automated feed-reader retrieval: *"Once subscribed, your feed reader will automatically retrieve and display the latest updates as they are published on the BSE website"*.
  * Verified feeds: Corporate Announcements `https://www.bseindia.com/data/xml/announcements.xml` (~1,071 posts/day); Board Meetings `https://beta.bseindia.com/Data/XML/BoardMeetingsFeed.xml`; Financial Results `https://www.bseindia.com/Data/XML/FinancialResultsFeed.aspx`; Corporate Actions `https://www.bseindia.com/data/XML/CorpActionFeed.aspx`.
* **Reliability/caveats:** Provided *"AS IS"* and *"WITH ALL FAULTS"* with no warranty of timeliness or uninterrupted delivery. Keyed by 6-digit BSE scrip code (map to NSE symbols via broker instrument master).

---

## 3. Datasets with NO compliant source and recommended degraded behaviour

1. **Historical / post-outage catch-up archive of NSE corporate announcements (Q4):** No compliant ₹0/mo bulk archive exists on `nsearchives` or broker APIs. **Degraded behaviour:** Decouple ingestion from your trading PC via a ₹0 always-on cloud cron polling NSE + BSE RSS every 5–10 minutes; if that still suffers downtime, query Upstox `GET /v2/news` (7-day rolling window) on startup to flag affected F&O symbols and tighten/disable intraday entries on unverified gap-window stocks.
2. **Real-time XBRL financial-results URL index (Q5):** Unless manual inspection confirms `Financial_Results.xml` emits direct `/corporate/xbrl/*.xml` links (UNVERIFIED) and never drops bursts past its tiny buffer, there is no compliant ₹0/mo discovery feed for minute-of-filing XBRL. **Degraded behaviour:** Treat any F&O stock with a Reg 29 results-day match (Q1) or a newly posted `Outcome of Board Meeting` / `Financial Results` RSS item as an event-volatility blackout/flag rather than attempting automated XBRL EPS parsing; use Upstox Fundamentals API for EOD/post-release fundamentals.
3. **Structured, broker-maintained results/board-meeting calendar (Q1):** No ₹0/mo broker API exposes upcoming board-meeting dates. **Degraded behaviour:** Continuously build your own local calendar from NSE `Board_Meetings.xml` + BSE `BoardMeetingsFeed.xml` + Reg 29 RSS filings, and treat any missed-poll window as "unknown calendar state" (no event-free assumption).

---

## 4. Sources

1. Upstox Developer API — Full Market Quotes V3 (`https://upstox.com/developer/api-documentation/get-full-market-quote-v3/`; Sep 4, 2026; PRIMARY)
2. Upstox Developer API — Market Data Feed V3 (`https://upstox.com/developer/api-documentation/v3/get-market-data-feed/`; Sep 2026; PRIMARY)
3. Upstox Developer API — CAS Market Data Announcement (`https://upstox.com/developer/api-documentation/announcements/market-quote-v3-full-quotes/`; Sep 4, 2026; PRIMARY)
4. Upstox Developer API — Rate Limits & Standard Plan (`https://upstox.com/developer/api-documentation/rate-limiting/`; 2026; PRIMARY)
5. Upstox Developer API — FII Activity Data (`https://upstox.com/developer/api-documentation/get-fii-data/`; May 11, 2026; PRIMARY)
6. Upstox Developer API — DII Activity Data (`https://upstox.com/developer/api-documentation/get-dii-data/`; May 11, 2026; PRIMARY)
7. Upstox Developer API — Get Corporate Actions (`https://upstox.com/developer/api-documentation/get-corporate-actions/`; May 4, 2026; PRIMARY)
8. Upstox Developer API — Get News (`https://upstox.com/developer/api-documentation/get-news/`; Apr 17, 2026; PRIMARY)
9. BSE India — Website Policies / Terms of Use (`https://beta.bseindia.com/static/about/website_policy.html`; accessed Nov 2026; PRIMARY)
10. BSE India — RSS Feeds (`https://beta.bseindia.com/rss-feed.html`; accessed Nov 2026; PRIMARY)
11. BSE India — Corporate Announcements Disclaimer (`https://beta.bseindia.com/stock-share-price/debt-other/scripcode/521137/debt-corp-announcements/`; accessed Nov 2026; PRIMARY)
12. NSDL — Daily Trends in FPI Investments (`https://www.fpi.nsdl.co.in/Reports/Latest.aspx`; Nov 27, 2026; PRIMARY)
13. NSDL — DII Generate Report (`https://www.fpi.nsdl.co.in/web/Users/DIIGenerateReport.aspx?Rep=L`; Nov 26, 2026; PRIMARY)
14. NSDL — FPI Portal Terms & Conditions (`https://www.fpi.nsdl.co.in/TermsAndCondition.html`; 2014; PRIMARY)
15. NSE Archives — XBRL & F&O FII Stats samples (`https://nsearchives.nseindia.com/corporate/xbrl/INDAS_96366_914469_11082023010005.xml`, `https://nsearchives.nseindia.com/content/fo/fii_stats_23-Nov-2026.xls`; Aug 2023 / Nov 23, 2026; PRIMARY)
16. Angel One SmartAPI — CAS Announcement & Market Data (`https://smartapi.angelone.in/smartapi/forum/topic/5633/closing-auction-session-cas-upcoming-changes-from-03-aug-2026`, `https://smartapi.angelbroking.com/docs`; Aug 3, 2026; PRIMARY)
17. Angel One Knowledge Center — Pre-Open Session Timings Effective Sep 7, 2026 (`https://www.angelone.in/knowledge-center/online-share-trading/what-is-premarket-trading`; Sep 4, 2026; SECONDARY)
18. DhanHQ v2 API Docs — Market Quote & Live Market Feed (`https://dhanhq.co/docs/v2/market-quote/`, `https://dhanhq.co/docs/v2/live-market-feed/`; 2024–2026; PRIMARY)
19. DataDaemon (DEV.to) — Empirical NSE RSS & Announcement Volume Audit (`https://dev.to/datadaemon/is-there-an-nse-india-api-for-corporate-announcements-corporate-actions-and-bulk-deals-json-2d48`; Nov 10, 2026; SECONDARY)
20. CAIRR & AskSolique — SEBI LODR Regulation 29 Two-Working-Day Amendment (`https://ca2013.com/lodr-regulation-29/`, `https://asksolique.ai/blog/sebi-lodr-regulation-29-prior-intimation`; May 17, 2024 / Sep 11, 2026; SECONDARY)
21. Feeder.co — Verified BSE & NSE RSS Feed Directory (`https://feeder.co/discover/c0cf2ad8f9/bseindia-com-corporates-ann-html`, `https://feeder.co/discover/site/nseindia.com`; Nov 2026; SECONDARY)
22. Tapetide — FII/DII Data Sources Comparison (`https://tapetide.com/compare/best-website-fii-dii-data`; Oct 25, 2026; SECONDARY)
23. ZoneBoard — DhanHQ Data API Pricing (`https://zoneboard.in/connect-guide`; 2026; SECONDARY)
24. OIData — Shoonya API Market Data Review (`https://www.oidata.in/blog/shoonya-api-market-data`; Sep 22, 2026; SECONDARY)
