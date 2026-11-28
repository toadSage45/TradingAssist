# Phase 2: Chunked Research Prompts (parallel agents + 1 compiler)

**Phase 2 scope** (from `docs/IMPLEMENTATION_PLAN.md`): the deterministic multi-factor screener and watchlist funnel. It covers the history backfill (daily + 1m/5m bars), factor computation (CPR, NR4/NR7/inside day, Wilder ATR%, viability floors, time-of-day RVOL, relative strength vs NIFTY/sector), **Stage A at 09:12:30 IST** (after pre-open matching) and **Stage B at 09:20:02 IST** (after the first 5-minute candle). No LLM is involved anywhere in this phase.

## How to run this

1. Open **4 separate agent chats** (normal web-search mode is enough; Deep Research isn't needed).
2. Paste **one chunk per chat**: 2A, 2B, 2C, 2D. Each prompt is self-contained. Run them at the same time.
3. Save each answer as `docs/research-reports/phase-2/2A.md` … `2D.md`.
4. Open one more chat, paste the **COMPILE prompt** (at the bottom) and then all four reports. Save its output as `docs/research-reports/phase-2/phase-2-compiled.md`.
5. Hand the compiled report to me (Claude), plus the raw chunk reports if you have them.

| Chunk | Topic | Why it's separate |
|---|---|---|
| **2A** | Historical & intraday data: sources, backfill, corporate-action adjustment, survivorship, storage, data quality | Data engineering + broker API facts |
| **2B** | Factor definitions & evidence: are the screener's factors and thresholds sound for NSE intraday? What's missing? | Market-microstructure research |
| **2C** | Implementation: Polars 2.x / numba patterns, point-in-time correctness, latency, reference implementations for testing | Software engineering |
| **2D** | Validating the funnel: how to measure whether the screener picks the right stocks, without overfitting | Quant methodology |

Each chunk is capped at about 3,000 words.

---

## CHUNK 2A — Historical & Intraday Market Data (sources, backfill, quality)

```text
===== BEGIN CHUNK 2A =====
# SHARED CONTEXT (read first)
Project: "TradeAssist", a personal-use, single-user INTRADAY trading system for NSE India cash equities. Universe: the ~200 F&O-eligible stocks (traded in the cash segment, intraday/MIS). Solo developer in India.
ZERO-BUDGET RULE: the owner cannot spend money. Prefer free, open-source, self-hosted or free-tier options. For EVERY recommendation, state the monthly cost in ₹. If something unavoidably costs money, say so, give the cheapest paid option AND the best free alternative, and what is lost by going free.
COMPLIANCE RULE (verified Nov 2026): NSE's and BSE's website Terms of Use prohibit scraping or automated access to www.nseindia.com (incl. /api/*) and api.bseindia.com. Allowed: broker APIs under the broker's terms, NSE's published files on nsearchives.nseindia.com, official RSS feeds, and niftyindices.com published files. Do NOT recommend scraping or bot-protection bypass.
Already decided: market-data broker = Upstox (₹0 Standard plan, read-only Analytics Token; Full Quotes V3, WebSocket V3, historical candles). The execution broker may differ (Angel One / Upstox / Shoonya shortlist). Research node = developer's home PC (8–16 GB RAM, no GPU); execution node = Oracle Cloud Always Free ARM64 VM (2 OCPU, 8–12 GB RAM).
Stack: Python 3.14, polars 2.x (note: lazy joins/group_by don't preserve row order by default), numpy, numba, DuckDB + ZSTD Parquet lake (Hive-partitioned), PostgreSQL 18, Valkey 8.1, pydantic v2, msgspec. Prices are stored as integer paise; all times are timezone-aware IST via an injectable Clock (identical code in live, replay and backtest).
Date: late November 2026. Prefer 2025–2026 sources. Give library versions with release dates. Write "UNVERIFIED" when you can't confirm something. Never invent URLs, endpoints, field names or limits.
Phase 2 needs: ≥ 60 trading days of DAILY OHLCV and ≥ 20 trading days of 1-minute (and 5-minute) bars for the ~200 F&O stocks, NIFTY 50, and ~9 NSE sectoral indices (BANK, IT, AUTO, PHARMA, METAL, FMCG, ENERGY, REALTY, FIN SERVICE); refreshed every evening; read at 09:12–09:20 IST by the screener. Backtests (a later phase) will want 2–3 years of 1-minute history.

# OUTPUT FORMAT (strict; about 3,000 words max; be decisive; no long introductions)
## 1. Key decisions (≤ 10 bullets)
## 2. Findings: one subsection per question (Q1, Q2, …), each with: answer, recommendation, alternatives, monthly cost (₹), pitfalls, source refs [n]
## 3. Decision rows (markdown table): | ID | Topic | Decision | Package==version (release date) or service/endpoint | Monthly cost (₹) | Confidence H/M/L | Sources |   (IDs 2A-01, 2A-02, …)
## 4. Snippets (only those requested below)
## 5. Open questions & UNVERIFIED items
## 6. Sources (numbered; URL; document date; PRIMARY or SECONDARY)

# YOUR CHUNK: 2A — Historical & intraday market data
Q1. Upstox historical candle API (v2/v3) in Nov 2026: endpoints, supported intervals (1m, 3m, 5m, 15m, day), max range per request, how far back 1-minute data goes, rate limits, whether candles include volume and OI, whether they're adjusted for corporate actions, whether the Analytics Token works for them, and how intraday (current-day) candles behave. Same for indices (NIFTY 50, sectoral indices: instrument keys).
Q2. Free alternatives/backups for history: Angel One SmartAPI historical, FYERS Standard historical, Shoonya, NSE UDiFF bhavcopy (daily, from nsearchives), niftyindices.com historical index files, `jugaad-data` (does it only use permitted archive files?). Compare depth, limits, adjustment, and ToS for automated personal use.
Q3. Corporate-action adjustment: how to adjust daily and intraday history for splits, bonuses, rights and large special dividends. Compliant free sources for corporate actions (NSE Corporate_action.xml RSS, Upstox corporate-actions API, bhavcopy changes). Back-adjustment vs forward-adjustment for ATR/CPR/RVOL (volume adjustment too). Known pitfalls.
Q4. Survivorship & universe history: how to reconstruct which stocks were in the NSE F&O list on each historical date (fo_mktlots.csv history? NSE circulars on F&O inclusion/exclusion? archived contract files?), and symbol changes/mergers (ISIN-based mapping). Free, compliant sources only.
Q5. Building bars: should the screener use broker-provided 1-minute candles, or build bars from the WebSocket tick stream? Differences (timestamps, the 09:15 first candle, pre-open trades, auction prints, partial candles), and how to reconcile intraday WS-built bars with the broker's historical candles in the evening.
Q6. Time-of-day RVOL inputs: how to get the pre-open equilibrium quantity history (for RVOL at 09:12) when NSE keeps no pre-open archive. Must we record it ourselves daily from Upstox V3 (fields indicative_equilibrium_quantity etc.)? How long until there's enough history? Any proxy for the bootstrap period?
Q7. Storage & data quality: a recommended Parquet layout (partitioning, row-group sizes, sort keys) for ~200 symbols × years of 1-minute bars; data-quality checks (gaps, zero-volume bars, circuit-locked stocks, bad ticks, holiday/special sessions, timestamp alignment, duplicate candles); backfill duration estimates under the rate limits; an idempotent nightly job design.
Snippets requested: (a) a source comparison table (source | data | depth | limits | adjusted? | cost | ToS OK?); (b) the Parquet schema + partition layout; (c) a list of data-quality checks with thresholds.
===== END CHUNK 2A =====
```

---

## CHUNK 2B — Screener Factors: Definitions, Evidence & Thresholds

```text
===== BEGIN CHUNK 2B =====
# SHARED CONTEXT (read first)
Project: "TradeAssist", a personal-use, single-user INTRADAY trading system for NSE India cash equities. Universe: the ~200 F&O-eligible stocks (traded in the cash segment, intraday/MIS). Solo developer.
ZERO-BUDGET RULE: the owner cannot spend money; recommend only free data/tools, and state ₹ cost if anything isn't free.
COMPLIANCE RULE: no scraping of www.nseindia.com or api.bseindia.com; data comes from the broker API (Upstox), NSE published files and official RSS.
Market facts (verified Nov 2026): pre-open 09:00–09:10 (random close 09:08–09:10), matching 09:10–09:12, continuous trading 09:15–15:30 for all cash stocks from 7 Dec 2026; intraday costs ≈ STT 0.025% sell + exchange 0.00307%/side + stamp 0.003% buy + brokerage ≤ ₹20/order + GST; the system rejects trades whose stop is tighter than 0.50% of price (friction) and risks 0.75% of equity per trade.
How the screener is used: Stage A (09:12:30) picks the top 25 of ~200 F&O stocks; Stage B (09:20:02, after the first 5-minute candle) narrows to 8–10 "active" stocks. A downstream deterministic Smart-Money-Concepts engine (swings, BOS/ChoCh, order blocks, fair-value gaps, liquidity sweeps on 15m/5m/1m) then looks for trade setups only in those 8–10 stocks during 09:20–14:45. A filing-based catalyst score (bullish/bearish/neutral/veto) is also available per stock.
CURRENT SPEC TO CRITIQUE:
  • CPR from T-1: P=(H+L+C)/3, BC=(H+L)/2, TC=2P−BC; width% = |TC−BC|/P·100; narrow if width < 0.25% OR in the bottom 20th percentile of the stock's own last 20 days.
  • Compression: NR7, NR4 (T-1 range is the smallest of the last 7/4 days), inside day.
  • Viability floor: Wilder ATR(14)% ≥ 1.80%; price ≥ ₹100; 20-day median daily traded value ≥ ₹50 crore.
  • Stage A: (narrow CPR OR NR7) AND 0.35% ≤ |pre-open gap| ≤ 2.50% AND pre-open buy/sell imbalance in the gap direction AND no catalyst veto; rank by gap strength + imbalance + relative strength + catalyst alignment → top 25. (A different research report suggested a gap "sweet spot" of 0.75–4.0%, imbalance ≥ 0.30, and a hard veto above |gap| 6%.)
  • RVOL_τ = cumulative volume up to time τ today ÷ median of the same cumulative volume over the last 20 days.
  • Relative strength: 5-day beta-adjusted excess return vs NIFTY 50 and the stock's sector index; z-score across the universe; plus opening gap minus index gap.
  • Stage B: RVOL at 09:20 ≥ 1.8 AND first 5-minute candle closes above TC (long) / below BC (short) AND direction agrees with sector RS and catalyst bias → top 8–10.
Date: late November 2026. Prefer India-specific evidence (NSE studies, academic papers, credible practitioner research). Mark anything without evidence as "practitioner heuristic" and anything you can't verify as "UNVERIFIED". Never invent study results or statistics.

# OUTPUT FORMAT (strict; about 3,000 words max; be decisive; no long introductions)
## 1. Key decisions (≤ 10 bullets)
## 2. Findings: one subsection per question (Q1, Q2, …), each with: answer, recommendation, evidence quality (study / practitioner / none), pitfalls, source refs [n]
## 3. Decision rows (markdown table): | ID | Topic | Decision | Exact formula / threshold | Evidence level | Confidence H/M/L | Sources |   (IDs 2B-01, 2B-02, …)
## 4. Snippets (only those requested below)
## 5. Open questions & UNVERIFIED items
## 6. Sources (numbered; URL; document date; PRIMARY or SECONDARY)

# YOUR CHUNK: 2B — Factor definitions, evidence & thresholds
Q1. CPR: is narrow CPR (and the 0.25% / 20th-percentile rule) supported by any evidence for predicting trending/expansion days on NSE stocks? Better-founded compression measures (NR7/NR4, inside days, ATR contraction, Bollinger bandwidth percentile, prior-day range vs ATR)? Recommend a compression definition with exact thresholds.
Q2. Opening gaps on NSE: evidence on gap continuation vs gap fill for F&O stocks by gap size; which gap band suits intraday continuation/breakout trading; resolve the conflict between 0.35–2.50% and 0.75–4.0%; should gaps above ~6% be vetoed? Distinguish news-driven gaps (catalyst present) from no-news gaps.
Q3. Pre-open order imbalance and equilibrium quantity: evidence that NSE pre-open imbalance or IEP volume predicts the first 15–60 minutes' direction or volatility (post-2010 pre-open studies, any post-Sep-2026 notes). How to compute a robust imbalance measure from total buy/sell quantity and equilibrium quantity; thresholds.
Q4. Relative volume: best definition for early-session RVOL (cumulative vs bar-by-bar, median vs mean, 20 vs 10 days, excluding expiry days/event days); threshold for "in play" at 09:20 (is 1.8 reasonable?); handling of the first-minute auction print.
Q5. Relative strength vs index and sector: is 5-day beta-adjusted excess return a sensible pre-market factor for intraday continuation? Alternatives (opening-range RS, day-1 RS, sector breadth). Which NSE sectoral index to map each F&O stock to (official industry classification source; free file) and how to handle stocks without a clean sector index.
Q6. Viability floors: is ATR% ≥ 1.8% right given a 0.50% minimum stop and Indian intraday costs? Recommend floors for ATR%, price, liquidity (traded value, spread/impact proxy from 5-level depth), and exclusions (F&O ban, ASM, circuit-limit proximity, results day).
Q7. Stage B trigger: is "first 5-minute candle closes above TC / below BC" a sound activity filter, or are opening-range breakout (ORB 5/15 min), VWAP position, or first-candle range vs ATR better? Recommend the Stage B rule set and the target count (8–10?).
Q8. Missing factors worth adding (deterministic, free data only): e.g., OI change in the stock's futures (long build-up/short covering), delivery % trends, prior-day close location in range, index regime filter (NIFTY trend/VIX level), day-of-week/expiry-day effects. Keep only those with evidence.
Snippets requested: (a) a final factor table (factor | exact formula | threshold | role: filter/rank | evidence level); (b) the recommended Stage A and Stage B rules written as pseudo-code; (c) a composite ranking formula (normalisation + weights) with rationale.
===== END CHUNK 2B =====
```

---

## CHUNK 2C — Implementation: Polars/Numba Patterns, Point-in-Time Correctness, Latency

```text
===== BEGIN CHUNK 2C =====
# SHARED CONTEXT (read first)
Project: "TradeAssist", a personal-use, single-user INTRADAY trading system for NSE India (~200 F&O stocks). Solo developer. ZERO-BUDGET RULE: free/open-source only; flag licences (AGPL/GPL/non-commercial).
Stack (decided): Python 3.14 (standard GIL), polars 2.x (streaming engine by default; lazy join/group_by do NOT preserve row order unless asked), numpy 2.x, numba 0.6x, DuckDB + ZSTD Parquet, PostgreSQL 18, msgspec, pydantic v2, pytest + hypothesis + syrupy + pytest-benchmark. Integer paise for prices; Decimal only in fee maths; float64 allowed inside indicator maths. Injectable Clock (RealClock/SimClock) — the SAME code runs live, in replay and in backtests; no wall-clock calls in domain code. Domain code is pure (no I/O). The screener runs on the execution node: Oracle Cloud ARM64 VM, 2 OCPU, 8–12 GB RAM.
What must be computed:
  • Nightly/pre-market (on ~60 daily bars × ~200 stocks): CPR levels/width/percentile, NR4/NR7/inside day, Wilder ATR(14) (recursive, seeded with SMA of first 14 TRs), ATR%, 20-day median traded value, 5-day beta-adjusted excess return vs NIFTY and sector index, per-time-bucket cumulative volume medians (for RVOL) from 20 days of 1-minute bars.
  • Live: at 09:12:30 IST, Stage A ranking from pre-open data (≤ 1 s budget); at 09:20:02, Stage B from the first 5-minute candle and RVOL at 09:20 (≤ 1 s budget). Results must be deterministic and stably sorted (ties broken by symbol).
Date: late November 2026. Prefer 2025–2026 sources. Give versions with release dates; write UNVERIFIED when unsure; never invent APIs.

# OUTPUT FORMAT (strict; about 3,000 words max; be decisive; no long introductions)
## 1. Key decisions (≤ 10 bullets)
## 2. Findings: one subsection per question (Q1, Q2, …), each with: answer, recommendation, alternatives, licence, pitfalls, source refs [n]
## 3. Decision rows (markdown table): | ID | Topic | Decision | Package==version (release date) | Monthly cost (₹) | Confidence H/M/L | Sources |   (IDs 2C-01, 2C-02, …)
## 4. Snippets (only those requested below)
## 5. Open questions & UNVERIFIED items
## 6. Sources (numbered; URL; document date; PRIMARY or SECONDARY)

# YOUR CHUNK: 2C — Implementation engineering
Q1. Polars 2.x patterns for per-symbol rolling factors: rolling windows over trading days (not calendar days), `group_by(...).agg` vs window functions (`over`), `rolling`/`group_by_dynamic` for intraday buckets, asof joins (stock vs index bars), and how to guarantee row order and determinism under the streaming engine. Known Polars 2.x breaking changes/pitfalls relevant here.
Q2. Recursive indicators (Wilder ATR, EMA-style smoothing): best way in Polars 2.x (`ewm_mean` with alpha=1/14 and adjust=False vs exact Wilder seeding) vs numba kernels; numerical equivalence with standard references; performance on ARM64.
Q3. Point-in-time correctness: how to structure the code so a factor computed for trading day T uses only data available before 09:12:30 on T (no lookahead), including the T-1 definition around holidays/special sessions, partially formed bars, and late-arriving corrections. Testing strategies that prove no lookahead (e.g., truncation equivalence tests).
Q4. Time-of-day RVOL implementation: bucketing by minutes-since-open with special sessions (Muhurat, shortened days), holidays in the 20-day window, missing minutes (no trades), and the pre-open equilibrium quantity as the 09:12 bucket. Data structures for an O(1) live lookup.
Q5. Cross-validation references for tests: compare TA-Lib (C library + Python wrapper; licence; Python 3.14/ARM64 wheels?), pandas-ta (status/licence in 2026), talipp, polars-talib / polars plugins, tulipy. Which to use only as a TEST oracle (not runtime), with exact tolerance expectations.
Q6. Latency & memory: realistic timings for Stage A/B on 200 symbols on a 2-OCPU ARM VM; whether to precompute everything into a small in-memory struct (msgspec) the night before; Polars thread settings (POLARS_MAX_THREADS) to avoid starving the trading event loop; warm-up/JIT considerations for numba at startup.
Q7. Composite ranking: robust cross-sectional normalisation (rank-based vs z-score with winsorisation), handling NaN/missing factors, deterministic tie-breaking, and how to log per-factor contributions for explainability.
Snippets requested: (a) a Polars 2.x snippet computing CPR width percentile, NR7 and Wilder ATR% per symbol with guaranteed ordering (≤ 40 lines); (b) a truncation-equivalence (no-lookahead) test sketch (≤ 25 lines); (c) a data structure sketch for the nightly precomputed screener state.
===== END CHUNK 2C =====
```

---

## CHUNK 2D — Validating the Screener without Overfitting

```text
===== BEGIN CHUNK 2D =====
# SHARED CONTEXT (read first)
Project: "TradeAssist", a personal-use, single-user INTRADAY trading system for NSE India cash equities (~200 F&O-eligible stocks). Solo developer. ZERO-BUDGET RULE: free data and tools only (Upstox ₹0 historical API, NSE published files such as bhavcopy, open-source Python). No scraping of NSE/BSE websites.
The screener's job: at 09:12:30 IST pick ~25 stocks likely to be "in play" today (trend/range expansion, clean directional movement), then at 09:20 narrow to 8–10. A separate engine then trades setups inside those stocks. Factors include pre-open gap and imbalance, narrow CPR / NR7 compression, ATR%, relative volume, relative strength vs NIFTY/sector, and a filing-based catalyst score.
Constraints: realistic intraday costs (≈ 4–5 bps round trip statutory + brokerage + slippage ~2.5 bps per leg); the trading engine needs stops ≥ 0.50% of price; available free history is about 2–3 years of 1-minute data (depth depends on broker API) and longer daily data. Pre-open data history must be recorded by us going forward (NSE keeps no free archive).
Date: late November 2026. Prefer quant-research and practitioner sources; mark heuristics as such; never invent statistics.

# OUTPUT FORMAT (strict; about 3,000 words max; be decisive; no long introductions)
## 1. Key decisions (≤ 10 bullets)
## 2. Findings: one subsection per question (Q1, Q2, …), each with: answer, recommendation, pitfalls, source refs [n]
## 3. Decision rows (markdown table): | ID | Topic | Decision | Metric / method / threshold | Confidence H/M/L | Sources |   (IDs 2D-01, 2D-02, …)
## 4. Snippets (only those requested below)
## 5. Open questions & UNVERIFIED items
## 6. Sources (numbered; URL; document date; PRIMARY or SECONDARY)

# YOUR CHUNK: 2D — Screener validation methodology
Q1. What should "the screener worked" mean? Propose target variables measured AFTER 09:20 only (e.g., intraday range / ATR, directional efficiency ratio, max favourable excursion in the gap direction, close location, whether a ≥ 0.5%-stop trade could reach 2R), and which is best aligned with a downstream breakout/structure-based intraday engine.
Q2. Evaluation design: compare the funnel's picks against baselines (random F&O stocks, top-RVOL only, top-|gap| only, all F&O stocks) using lift, rank-IC (Spearman between composite score and target), hit rates, and per-day top-k precision. How many trading days are needed for statistically meaningful conclusions; confidence intervals via block bootstrap over days.
Q3. Avoiding overfitting and data snooping with a solo developer's small sample: limiting threshold search, walk-forward splits by time, multiple-testing awareness (deflated metrics, White's reality check / SPA at a practical level), keeping a final untouched holdout period, and pre-registering thresholds.
Q4. Point-in-time hazards specific to screening: survivorship (today's F&O list applied to the past), corporate actions, look-ahead in "T-1" factors, using final rather than provisional data, and pre-open data that didn't exist historically (how to evaluate the pre-open factors when we only start recording them now: shadow mode, forward testing).
Q5. Interaction with the downstream engine: should the screener be evaluated on its own target or only through end-to-end strategy P&L? How to attribute performance to the screener vs the setup engine; how to avoid tuning the screener to one strategy's noise.
Q6. A practical, free toolchain for this research (Polars/DuckDB notebooks, vectorbt open-source vs custom, plotting), and a minimal report template (tables/plots) to review each screener change.
Snippets requested: (a) the evaluation protocol as a numbered checklist; (b) metric definitions with formulas; (c) a report template outline.
===== END CHUNK 2D =====
```

---

## COMPILE PROMPT (run after 2A–2D are done)

```text
===== BEGIN COMPILE PROMPT =====
# ROLE
You are a technical editor and quant/solution architect. Below this prompt I will paste FOUR research reports (chunks 2A–2D) written by different agents for Phase 2 (deterministic stock screener & watchlist funnel) of "TradeAssist", a personal-use, zero-budget NSE intraday trading system in Python 3.14 + Polars 2.x. Your job is to MERGE them into one consistent, implementation-ready Phase 2 report. Do NOT do new research and do NOT add facts that are not in the reports, except to point out an obvious contradiction or error.

# RULES
1. Keep every decision, number, formula, URL and version that a report supports. On disagreement prefer: PRIMARY sources over secondary → newer over older → evidence-backed (study) over practitioner heuristic → sourced over unsourced. If still unclear, keep both and list the conflict.
2. ZERO-BUDGET CHECK: flag anything that costs money and give its free alternative. COMPLIANCE CHECK: flag anything that scrapes www.nseindia.com or api.bseindia.com.
3. Preserve "UNVERIFIED" and "practitioner heuristic" labels. Do not upgrade confidence.
4. Make the factor definitions self-consistent: one exact formula and threshold per factor, used identically in the screener spec (2B), the implementation notes (2C) and the evaluation (2D).
5. Keep the chunk decision IDs (2A-01 …) in a "Source IDs" column for traceability.
6. Target about 4,000–5,000 words.

# OUTPUT FORMAT (strict)
## 1. Executive summary (≤ 12 bullets)
## 2. Final decision register: | ID (P2-01…) | Topic | Decision | Formula / package==version / endpoint | Cost (₹/mo) | Confidence | Source IDs |
## 3. Data plan: sources table, backfill plan, corporate-action adjustment, survivorship approach, Parquet schema, nightly job, data-quality checks
## 4. Final factor specification: | Factor | Exact formula | Threshold | Role (filter / rank) | Evidence level | Source IDs |
## 5. Stage A and Stage B rules (pseudo-code) + composite ranking formula
## 6. Implementation notes: Polars/numba patterns, point-in-time rules, RVOL buckets, latency/memory budget, test oracles and tolerances
## 7. Validation protocol: targets, baselines, metrics, sample sizes, walk-forward + holdout, report template
## 8. Changes vs the current spec (what to change in the existing Phase 2 plan, item by item)
## 9. Pinned dependency additions (package==version, release date; research-node / execution-node / dev)
## 10. Conflicts between reports and how they were resolved (or left open)
## 11. Open questions for the developer
## 12. Consolidated sources (deduplicated, numbered, with which chunk cited them)

Now wait for the four reports, which follow this prompt. If fewer than four are pasted, compile what you have and list the missing chunks at the top.
===== END COMPILE PROMPT =====
```
