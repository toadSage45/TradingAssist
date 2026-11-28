# Phase 2 Compiled Research Report (chunks 2A–2D)

> **Provenance:** output of the COMPILE prompt in `docs/research-prompts/phase-2-screener.md`, pasted into the Claude session on 2026-11-28 and saved here as received. Chunk 2D was truncated after Q6, so its decision rows and sources are missing.
> **How the plan uses it:** `docs/IMPLEMENTATION_PLAN.md` → Phase 2 and Appendix I. Appendix I lists the corrections, including a Stage B trigger that is still impossible as compiled and an index "VWAP" that has no volume.

---

**Missing / truncated chunks at top:** All four files were pasted, but **2D is truncated after Q6**. Its decision-row table, snippets, open-questions section and source list are absent. The compile below uses the available 2D material and flags the gap.

## 1. Executive summary (≤ 12 bullets)

- **Zero-budget check passes:** every data source and tool in this merge is ₹0/month. No paid data service is required for Phase 2.
- **Compliance check passes with one prohibition:** use `nsearchives.nseindia.com`, `niftyindices.com`, broker APIs and GitHub-derived NSE circular tables. **Do not scrape `www.nseindia.com` or `api.bseindia.com`.** `jugaad-data` is acceptable only for NSE archive downloads, not its `NSELive` live-quote class.
- **Primary history = Upstox History V3** (Analytics Token, ₹0): 1-minute from Jan-2022, daily from Jan-2000, split/bonus back-adjusted but **not dividend-adjusted**. Backup = FYERS Standard; third fallback = Angel One SmartAPI; daily cross-check = NSE UDiFF bhavcopy.
- **Corporate actions must be adjusted locally:** splits/bonuses from Upstox + NSE `Corporate_action.xml` RSS + Upstox Corporate Actions API; adjust prices and adjust volume by inverse ratio. Store raw and adjusted columns.
- **Point-in-time F&O universe:** use `aditya-jha/nse-historical-membership` PIT tables + NSE circular verification; join on **ISIN**, not symbol.
- **Parquet lake:** Hive partitions `exchange=NSE/segment=EQ/bar=1m/year=YYYY/month=MM/YYYY-MM-DD.parquet`; sort `(symbol, ts)`; row group target 65,536; ZSTD; integer paise; DuckDB `INSERT OR REPLACE` on `(symbol, ts)`.
- **Reject narrow CPR as a hard gate.** CPR is demoted to tertiary ranking only. Compression gate = **NR7 ∧ ATR(14)% ≥ 1.80% ∧ (prior range ≤ 0.70×ATR20 ∨ BB bandwidth percentile ≤ 0.25)**.
- **Gap continuation band = 0.75–2.50% with mandatory sector agreement; veto |gap| ≥ 3.0%.** Gap-downs of 1–2% with sector agreement are highest-priority continuation candidates.
- **RVOL = cumulative 09:15–09:20 volume ÷ 20-day median of same window**, excluding expiry/event days, min 15 valid observations; threshold **≥ 1.80**; 10% haircut if first-minute print > 50% of 5-minute cumulative volume.
- **Stage B trigger is a corrected three-condition ORB/VWAP/RVOL rule**, not the original "5-min close above 09:15–09:20 OR high" wording, which is internally impossible as written. Target **6–8 stocks**; do not lower thresholds if fewer pass.
- **Add only evidence-supported missing factors:** ORRS, sector breadth, index regime (NIFTY 20-day VWAP + India VIX > 20), prior-day close location. Exclude OI change and delivery % from deterministic intraday decisions.
- **Validation:** pre-register thresholds; evaluate MFE_gap/ATR ≥ 1.0 + CLV ≥ 0.60, 2R reachable; use paired circular block bootstrap (20-day blocks, 2,000 reps), walk-forward, untouched 6–12 month holdout, DSR/White Reality Check/Hansen SPA.

## 2. Final decision register

| ID | Topic | Decision | Formula / package==version / endpoint | Cost (₹/mo) | Confidence | Source IDs |
|---|---|---|---|---|---|---|
| P2-01 | Primary history | Upstox History V3, Analytics Token | `/v3/historical-candle/{instrument_key}/{unit}/{interval}/{to_date}/{from_date}`; minutes Jan-2022, days Jan-2000; 50 req/s, 500/min, 2,000/30 min | 0 | H | 2A-01, 2A-02 |
| P2-02 | Backup 1-min | FYERS Standard | FYERS API v3; 1-min Jul-2017; 5 req/s, 50/min | 0 | M | 2A-03 |
| P2-03 | Third fallback | Angel One SmartAPI | `getCandleData`; 30-day 1-min windows; 3 req/s | 0 | L | 2A-04 |
| P2-04 | Daily backup | NSE UDiFF bhavcopy | `nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv.zip` | 0 | H | 2A-05 |
| P2-05 | Corporate actions | Local back-adjustment | Splits/bonus from Upstox; dividends/rights from NSE `Corporate_action.xml` + Upstox Corporate Actions API; volume × 1/r | 0 | H | 2A-06 |
| P2-06 | PIT universe | `fno_membership_history.csv` + circular cross-check | `aditya-jha/nse-historical-membership`; join on ISIN | 0 | M | 2A-07 |
| P2-07 | Bar authority | Broker 1-min API, not WS-built bars | Upstox `/intraday/` + range endpoint | 0 | H | 2A-08 |
| P2-08 | Pre-open data | Record daily from Upstox V3; bootstrap RVOL with open-1m volume | `ieq` / `indicative_equilibrium_quantity`; record 09:07:30–09:08 and 09:12 snapshots | 0 | H | 2A-09 |
| P2-09 | Parquet layout | Hive day files, sort `(symbol,ts)`, row group 65,536 | polars==2.0.0 + DuckDB 1.x + ZSTD + integer paise | 0 | H | 2A-10 |
| P2-10 | Nightly job | Idempotent staging→partition merge | DuckDB `INSERT OR REPLACE` on `(symbol, ts)` | 0 | H | 2A-11 |
| P2-11 | CPR role | Demote to ranking only; no hard gate | CPR width% percentile rank; score = 1 − percentile; weight 0.05 | 0 | M | 2B-01 |
| P2-12 | Compression | NR7 + ATR floor + secondary range/BB gate | `NR7=1 ∧ ATR14%≥1.80 ∧ (range(T-1)≤0.70×ATR20 ∨ BB_pct≤0.25)` | 0 | M | 2B-02 |
| P2-13 | Gap band | Continuation 0.75–2.50%, sector agreement mandatory | `0.75 ≤ \|gap\| ≤ 2.50 ∧ sign(gap)=sign(sector_gap) ∧ \|sector_gap\|≥0.5\|gap\|` | 0 | H | 2B-03 |
| P2-14 | Gap veto | Veto \|gap\| ≥ 3.0% for continuation | `\|gap\| ≥ 3.0` → exclude Stage A continuation | 0 | H | 2B-04 |
| P2-15 | POIR | Ranking/tie-breaker only; not hard filter | `POIR=(B_eq−S_eq)/(B_eq+S_eq+ε)` from 09:12 snapshot; \|POIR\|≥0.30 in gap direction; weight ≤0.10; NaN if B/S unavailable | 0 | L | 2B-05 |
| P2-16 | RVOL definition | Cumulative same-time-of-day, 20-day median | `RVOL_0920 = cumvol(09:15–09:20) ÷ median(cumvol same window, 20 valid days)`; min 15 valid; exclude expiry/event days | 0 | M | 2B-06, 2C-06 |
| P2-17 | RVOL threshold | Stage B gate ≥1.80; auction haircut | `RVOL_0920 ≥ 1.80`; if first-minute volume > 50% of 09:15–09:20 cumvol, multiply RVOL by 0.90 | 0 | M | 2B-07 |
| P2-18 | ATR floor | Keep 1.80% | Wilder ATR(14)/close×100 ≥ 1.80% | 0 | M | 2B-11, 2C-03 |
| P2-19 | Liquidity/exclusions | ₹50 cr median + impact cost; hard excludes | 20d median traded value ≥₹50 cr; 5-level depth slippage ≤0.15%; exclude F&O ban, ASM/GSM≥2, within 2% of circuit band, results day unless neutral+sector-driven | 0 | H | 2B-12, 2B-13 |
| P2-20 | 5-day RS | Retain low weight | winsorized z-score of 5-day beta-adjusted excess return; weight ≤0.10 | 0 | L | 2B-08 |
| P2-21 | ORRS | Add opening-range RS vs sector | `ORRS = 5-min stock return − 5-min sector index return`; ≥0 long, ≤0 short; Stage B weight 0.20 | 0 | M | 2B-09 |
| P2-22 | Sector mapping | NSE industry classification file | Most granular NSE sectoral index; broad-market fallback + 50% RS weight haircut | 0 | H | 2B-10 |
| P2-23 | Stage B trigger | Corrected ORB + VWAP + RVOL + candle range | OR=09:15–09:19 high/low; 09:20:02 close beyond OR; price correct side VWAP; RVOL≥1.80; 0.25≤5-min range/ATR14≤0.50 | 0 | M | 2B-14 |
| P2-24 | Stage B count | Target 6–8; do not lower thresholds | If <6 pass, accept smaller list or no trades | 0 | M | 2B-15 |
| P2-25 | Index regime | Suppress counter-regime setups when VIX>20 | Long suppressed if NIFTY<20d VWAP ∧ VIX>20; short suppressed if NIFTY>20d VWAP ∧ VIX>20 | 0 | M | 2B-16 |
| P2-26 | Prior-day close location | Low-weight ranking feature | `CLV_prev=(C−L)/(H−L)`; long score=CLV_prev, short score=1−CLV_prev; weight ≤0.05 | 0 | L | 2B-17 |
| P2-27 | Polars row order | Explicit sort; `maintain_order=True`; final `sort("symbol")` | polars==2.0.0 | 0 | H | 2C-01, 2C-02 |
| P2-28 | Wilder ATR | Exact SMA seeding + recursion in numba; `ewm_mean(adjust=False)` only for non-Wilder smoothing | numba==0.6x exact version UNVERIFIED | 0 | H | 2C-03 |
| P2-29 | PIT rule | `available_at <= T 09:12:30`; session calendar; truncation-equivalence test | in-house | 0 | H | 2C-05 |
| P2-30 | Composite ranking | rank(pct=True) + available-weight renormalization + `(-composite, symbol)` tie-break | polars==2.0.0 | 0 | H | 2C-10 |
| P2-31 | Validation | MFE/ATR + CLV primary; block bootstrap; DSR; holdout | 20-day circular blocks, 2,000 reps; DSR>0 minimum; holdout 6–12 months | 0 | H | 2D-Q1..Q3 |
| P2-32 | Toolchain | Parquet + DuckDB + Polars + custom event loop; vectorbt only sanity checks | DuckDB 1.x exact UNVERIFIED; vectorbt version UNVERIFIED | 0 | M | 2D-Q6 |

## 3. Data plan

### 3.1 Sources table

| Source | Data | Depth | Limits | Adjusted? | Cost | ToS / compliance |
|---|---|---|---|---|---|---|
| Upstox V3 | 1m–1M OHLCV+OI | 1m Jan-2022; 1d Jan-2000 | 50/s, 500/min, 2,000/30 min | Split/bonus only; dividends not adjusted | ₹0 | Broker API, OK |
| FYERS Standard | 1m–1d | 1m Jul-2017 | 5/s, 50/min, 5k/day | Likely split/bonus; dividends UNVERIFIED | ₹0 | Broker API, OK |
| Angel One SmartAPI | 1m–1d | 1m 30-day windows; 1d 2000 days | 3/s, 120–180/min | UNVERIFIED | ₹0 | Broker API, OK; recurring 403s in 2026 |
| Shoonya | 1m–1d | UNVERIFIED | UNVERIFIED | UNVERIFIED | ₹0 | Not recommended as historical source |
| NSE UDiFF bhavcopy | Daily OHLCV+ISIN | Full archive | Files | Raw/unadjusted | ₹0 | Permitted archive |
| niftyindices.com | Index daily / constituents | Long history | Files | N/A | ₹0 | Published files, OK |
| `nsearchives.nseindia.com` RSS | Corporate actions | Recent feed | Files | Raw | ₹0 | Permitted archive/RSS |
| `aditya-jha/nse-historical-membership` | F&O/index PIT membership | Through 2026-10-28 | GitHub | N/A | ₹0 | Derived from NSE circulars; verify recent changes |
| `jugaad-data` | Bhavcopy wrapper | Same as archive | N/A | Raw | ₹0 | OK only for archive files; **not** `NSELive` |

### 3.2 Backfill plan

- **1-minute:** Upstox monthly windows for 200 symbols × 3 years ≈ 7,200 requests. At 2,000/30 min ≈ 1.11 req/s sustained, about **1.8 hours** sequential; plan **2–3 hours** respecting 500/min.
- **Daily:** 200 symbols × 1 ten-year chunk = 200 requests; trivial.
- **5-minute:** derive from 1-minute locally; do not spend API calls unless needed.
- **FYERS backup:** slower at 50/min; use only for pre-2022 1-min gaps.
- **Pre-open IEQ:** start recording immediately; no free historical archive exists. Bootstrap RVOL with opening 1-minute volume for first ~60 sessions, flagged `rvol_source='proxy_open_vol'`.

### 3.3 Corporate-action adjustment

- **Splits/bonuses:** ratio `r=new/old`; multiply pre-ex prices by `r`, pre-ex volumes by `1/r`.
- **Rights:** use published ratio where available; otherwise calculate theoretical factor and flag **UNVERIFIED**.
- **Special dividends:** subtract dividend from pre-ex prices for ATR/CPR/RVOL stability; store raw and adjusted.
- **Back-adjust, never forward-adjust**, because indicators look backward and live price must remain true traded price.
- Store `source`, `is_adjusted`, `available_at`.

### 3.4 Survivorship

Use PIT `universe_history(isin, symbol, start_date, end_date, reason)` from the membership repo; cross-check last 12 months against NSE circulars. Keep delisted/renamed symbols; join on ISIN. If a stock-day cannot be reconstructed, exclude it rather than use today's F&O list.

### 3.5 Parquet schema

1-minute bars: `symbol` string, `isin` string, `ts` timestamp[us, IST] bar start, `open_paise/high_paise/low_paise/close_paise` int64, `volume` int64, `oi` int64 nullable, `source` string (`upstox_api`/`fyers_api`/`ws_built`), `is_adjusted` bool, `available_at` timestamp. Partition: `exchange=NSE/segment=EQ/bar=1m/year=YYYY/month=MM/YYYY-MM-DD.parquet`; daily: `bar=1d/year=YYYY/month=MM/YYYY-MM.parquet`. Sort `(symbol, ts)`; ZSTD 3–6; row group 65,536.

### 3.6 Nightly job

1. Determine last completed trading day from NSE calendar.
2. Fetch 1-min after 15:35 IST; fetch daily; cross-check close/volume vs bhavcopy.
3. Validate DQ checks; retry once; flag failures.
4. Write staging Parquet; DuckDB `INSERT OR REPLACE` on `(symbol, ts)`.
5. Update `manifest.json` with date, symbol count, checksum, status.
6. Run 16:00–18:00, after screener reads.

### 3.7 Data-quality checks

| Check | Threshold / rule | Action |
|---|---|---|
| 1-min gap | Expected 375 bars/session; flag if <370 | Investigate holiday/special session |
| Zero-volume bar | `volume==0` and OHLC equal | Mark `no_trade`; exclude from RVOL denominator |
| Circuit-locked | `high==low` ≥3 consecutive bars | Exclude volatility features |
| Spike | `\|close/prev_close−1\|>20%` without corp action | Quarantine; cross-check bhavcopy |
| Duplicate | Same `(symbol, ts)` | Keep `upstox_api` over `ws_built` |
| OHLC integrity | `low≤open,close≤high`; `low≤high` | Reject |
| Close vs bhavcopy | >0.5% difference | Flag split-adjustment mismatch |
| Volume vs bhavcopy | >5% difference | Flag partial-day fetch |

## 4. Final factor specification

| Factor | Exact formula | Threshold | Role | Evidence level | Source IDs |
|---|---|---|---|---|---|
| Gap size | `gap = (preopen_price − prior_close)/prior_close × 100`, where `preopen_price` is latest pre-open equilibrium snapshot ≤09:12:30 | 0.75–2.50% for continuation; `\|gap\|≥3.0%` veto | Filter | Study | 2B-03, 2B-04 |
| Sector gap agreement | `sign(gap)=sign(sector_gap) ∧ \|sector_gap\| ≥ 0.5\|gap\|` | Required | Filter | Study | 2B-03 |
| NR7 | `range(T−1)=min(range(T−1..T−7))` | `=1` | Filter | Practitioner | 2B-02 |
| ATR(14)% | Wilder ATR(14)/close×100; exact SMA of first 14 TRs then recursion | ≥1.80% | Filter | Practitioner | 2B-11, 2C-03 |
| Prior range vs ATR20 | `range(T−1)/ATR20` | ≤0.70 as secondary gate | Filter | Practitioner | 2B-02 |
| BB bandwidth percentile | `(upper−lower)/mid`, 20-day bandwidth percentile of 100-day history | ≤0.25 as secondary gate | Filter | Practitioner | 2B-02 |
| POIR | `(B_eq−S_eq)/(B_eq+S_eq+ε)` from 09:12 pre-open; NaN if B/S unavailable | `\|POIR\|≥0.30` in gap direction | Rank/tie-break, weight ≤0.10 | Practitioner / UNVERIFIED | 2B-05 |
| RVOL_0920 | `cumvol(09:15–09:20) ÷ median(cumvol same window, 20 valid days)`; exclude expiry/event days; min 15 valid; 10% haircut if first-minute >50% cumvol | ≥1.80 | Filter Stage B | Practitioner | 2B-06, 2B-07 |
| ORRS | `5-min stock return − 5-min sector index return` | ≥0 long / ≤0 short | Rank, weight 0.20 | Practitioner | 2B-09 |
| 5-day RS z-score | winsorized z-score of 5-day beta-adjusted excess return; beta = 60-day rolling | Rank only; weight ≤0.10 | Rank | Practitioner | 2B-08 |
| Sector breadth | `% sector constituents above 20d VWAP` | Rank only; weight 0.10 | Rank | Practitioner | 2B-10 |
| Prior-day close location | `CLV_prev=(C−L)/(H−L)`; long score=`CLV_prev`, short score=`1−CLV_prev` | Rank only; weight ≤0.05 | Rank | Practitioner | 2B-17 |
| CPR width percentile | Corrected standard: `P=(H+L+C)/3; BC=(H+L)/2; TC=2P−BC; width%=100(TC−BC)/P`; 20-day percentile | Rank only; score=`1−pct`; weight 0.05 | Rank | Practitioner | 2B-01, 2C snippet corrected |
| VIX regime | NIFTY 20d VWAP + India VIX | Suppress counter-regime if VIX>20 | Regime filter | Practitioner | 2B-16 |
| Liquidity | 20d median traded value; 5-level depth slippage | ≥₹50 cr; ≤0.15% | Filter | Practitioner | 2B-12 |
| Exclusions | F&O ban; ASM/GSM≥2; within 2% of circuit band; results day unless neutral+sector-driven | Hard exclude | Filter | Official NSE/SEBI | 2B-13 |
| Stage B candle range fit | `5-min range / ATR14` | 0.25–0.50 | Filter/rank | Practitioner | 2B-14 |

## 5. Stage A and Stage B rules + composite ranking

```text
# STAGE A (09:12:30)
universe = PIT_FNO_eligible(trading_day)

for stock in universe:
    if in FNO_ban: continue
    if ASM_stage >= 2: continue
    if abs(price - circuit_band_edge)/price < 0.02: continue
    if has_results_today and not (catalyst_neutral and sector_driven): continue
    if price < 100: continue
    if ATR14_pct < 1.80: continue
    if median_traded_value_20d < 50_crore: continue
    if depth_implied_slippage > 0.15%: continue

    gap = (preopen_price - prior_close)/prior_close*100
    if abs(gap) < 0.75 or abs(gap) >= 3.0: continue
    if sign(gap) != sign(sector_gap) or abs(sector_gap) < 0.5*abs(gap): continue

    compression = NR7 and (prior_range <= 0.70*ATR20 or BB_bandwidth_pct <= 0.25)
    if not compression: continue

    poir = (B_eq - S_eq)/(B_eq + S_eq + eps)   # NaN if B/S unavailable
    if not NaN(poir) and (abs(poir) < 0.30 or sign(poir) != sign(gap)): continue

    stock.stageA_score = composite_rank(stock)
ranked = sort_by((-stageA_score, symbol), top=25)
```

```text
# STAGE B (09:20:02), corrected from 2B:
for stock in stageA_list:
    rvol = cumvol_0915_0920 / median_cumvol_0915_0920_20d
    if first_minute_vol > 0.50 * cumvol_0915_0920: rvol *= 0.90
    if rvol < 1.80: continue

    # CORRECTION: OR uses 09:15–09:19 so 09:20 close can exceed it.
    or_high = max(high_0915_0919)
    or_low  = min(low_0915_0919)
    candle_range = high_0915_0920 - low_0915_0920
    if candle_range < 0.25*ATR14 or candle_range > 0.50*ATR14: continue

    long_trigger  = (close_0920 > or_high) and (close_0920 > VWAP_0920)
    short_trigger = (close_0920 < or_low)  and (close_0920 < VWAP_0920)
    if not (long_trigger or short_trigger): continue

    orrs = stock_return_5min - sector_return_5min
    if long_trigger and (orrs < 0 or catalyst_bias == "bearish"): continue
    if short_trigger and (orrs > 0 or catalyst_bias == "bullish"): continue

    if long_trigger and NIFTY_below_20dVWAP and VIX > 20: continue
    if short_trigger and NIFTY_above_20dVWAP and VIX > 20: continue

    stock.stageB_score = composite_rank_B(stock)
active = sort_by((-stageB_score, symbol), top=8)   # target 6–8
```

**Composite ranking:** use rank-based cross-sectional normalization per 2C. For each factor, `s_f = rank(pct=True)` if higher is better, else `1 − rank(pct=True)`; NaN stays NaN. `composite = 100 × Σ(w_f s_f)/Σ(w_f for available factors)`. Tie-break `(-composite, symbol)`.

Stage A weights: gap strength 0.25; POIR 0.15; compression 0.15; sector RS 0.15; 5-day RS 0.10; sector breadth 0.10; CPR narrowness 0.05; prior close location 0.05. Stage B weights: RVOL 0.30; ORRS 0.20; candle-range fit 0.15; catalyst alignment 0.15; VWAP distance 0.10; Stage A score 0.10.

## 6. Implementation notes

- **Polars 2.x:** set `POLARS_MAX_THREADS=2` before importing polars on the 2-OCPU ARM VM. Use `sort(["symbol","trading_day"])` → `group_by("symbol", maintain_order=True).agg(...)` → final `sort("symbol")`. Do not rely on implicit row order.
- **`over` vs `group_by`:** nightly one-row-per-symbol uses `group_by().agg`; minute-level factors that must preserve rows use `over` or `group_by_dynamic`.
- **Wilder ATR:** implement exact "SMA of first 14 TRs, then recursion" in a numba `@njit(cache=True)` kernel. `ewm_mean(alpha=1/14, adjust=False)` is not numerically equivalent at the seed; use only for non-Wilder smoothing. Warm up JIT nightly with real-shaped arrays.
- **asof joins:** `join_asof(..., by="symbol", strategy="backward", tolerance="1d")`; both sides sorted by asof key and `by` column. Default `tolerance=None` can reach across weekends/halts.
- **Point-in-time:** maintain `available_at`; Stage A accepts only `pre_open_data + nightly_state`; Stage B additionally accepts `first_5min_bar + rvol_0920`. Run truncation-equivalence tests: `f(data_full)` at T must equal `f(data_truncated_at_T)`.
- **RVOL buckets:** bucket label = `(ts − session_open).total_minutes()` from `session_calendar`; never hardcode 09:15. Muhurat 2026-11-08 opens 14:20 IST; missing minutes are not zero; if a day's bucket is entirely missing, exclude that day from that bucket's median.
- **Latency/memory:** nightly precompute all scalar factors and RVOL medians into `msgspec.Struct` arrays indexed by integer `symbol_id`. Live Stage A/B should be table lookup + cross-sectional rank, tens of ms. Do not keep 20 days of raw 1-minute bars resident; raw bars stay in Parquet. Import polars and run dummy query before 09:00.
- **Test oracles:** TA-Lib `ATR` is primary oracle, test-only; exact Wilder seeding; tolerance `atol≈1e-9` float64. `pandas-ta-classic` is secondary oracle. `pandas-ta` is not usable; `tulipy` is dead. Verify Python 3.14 ARM64 TA-Lib wheel availability.

## 7. Validation protocol

- **Primary success target:** MFE in gap direction from 09:20 ≥ 1.0 × daily ATR(14) **and** CLV ≥ 0.60, where `CLV=(Close−Low)/(High−Low)` over 09:20–15:30. Secondary: 2R reachable from 09:20 entry with 0.50% stop. DER diagnostic only.
- **Baselines:** random 25 F&O stocks; top-25 RVOL at 09:12; top-25 |gap|; all F&O unconditional. Primary baseline = top-RVOL.
- **Metrics:** lift = screener hit rate ÷ baseline hit rate; rank-IC per day between composite and target, averaged across days; hit rate; top-k precision for k=8,10,25.
- **Sample size:** 12 months minimum, 24 months preferred. Paired circular block bootstrap over days, block length 20 trading days, 2,000 replications, fixed seed. Report 95% percentile intervals.
- **Walk-forward:** train 6 months, test next 3, roll 3; freeze parameters in test block. Final untouched holdout 6–12 months; open once.
- **Overfitting gates:** pre-register thresholds and directions with SHA-256; record every variant tried. Accept only if lift vs top-RVOL lower bound >1.0, mean rank-IC lower bound >0, top-10 precision > top-RVOL baseline, and DSR >0 (DSR >0.5 stronger). Report White's Reality Check / Hansen's SPA alongside DSR.
- **Report template:** per run: registration hash; date range; universe count; factor weights; baseline lifts and CIs; rank-IC mean/CI; top-k precision; DSR; number of trials; holdout status; pass/fail per gate; attribution table per factor.

## 8. Changes vs the current spec

1. Replace narrow CPR hard filter with NR7 + ATR floor + range/BB secondary gate; CPR becomes rank-only.
2. Change gap continuation band to 0.75–2.50%; add sector agreement; veto |gap|≥3.0%.
3. Replace simple RVOL with cumulative same-time-of-day RVOL, 20-day median, min 15 valid days, expiry/event exclusion, 10% auction haircut.
4. Replace "5-min close above TC/BC" with corrected ORB + VWAP + RVOL + candle-range trigger; target 6–8.
5. Add ORRS and sector breadth; retain 5-day RS only at ≤10%; map sectors via NSE classification with broad-market fallback.
6. Add index regime filter (NIFTY 20d VWAP + VIX>20) and prior-day close location.
7. Exclude OI change and delivery % from deterministic intraday decisions.
8. Enforce PIT F&O universe with ISIN and delisted-symbol retention.
9. Add local corporate-action adjustment with raw/adjusted columns.
10. Change storage to Hive Parquet + DuckDB idempotent merge + msgspec nightly precompute.
11. Enforce Polars 2.x row-order discipline, exact Wilder ATR numba kernel, rank-based composite.
12. Add pre-registration, block bootstrap, DSR, walk-forward and single holdout.

## 9. Pinned dependency additions

| Package==version | Release date | Node | Notes |
|---|---|---|---|
| `polars==2.0.0` | 2026-10-06 | research / execution | Streaming default; explicit order required |
| `DuckDB 1.x` exact version UNVERIFIED | — | research / execution | `INSERT OR REPLACE`; Parquet SQL |
| `numba==0.6x` exact version UNVERIFIED | — | execution | ARM64 OK; JIT warm-up nightly |
| `msgspec` latest exact version UNVERIFIED | — | execution | compact Struct arrays |
| `TA-Lib==0.6.4` | 2025-06-08 | dev / test only | conda-forge linux-aarch64; BSD-2-Clause |
| `pandas-ta-classic==0.8.32` | 2026-09-14 | dev / test only | MIT secondary oracle |
| `vectorbt` open-source version UNVERIFIED | — | research / dev | daily sanity checks only |

## 10. Conflicts between reports and how resolved

| Conflict | Resolution |
|---|---|
| 2A flags first-minute auction print at >40% cumvol; 2B uses >50% + 10% RVOL haircut | Use 2B's exact 50%/0.90 haircut for factor consistency; keep 40% as an additional alert only. |
| 2A recommends final IEQ snapshot 09:07:30–09:08; 2B/2D use 09:12 | Log both snapshots; Stage A uses latest `available_at ≤09:12:30`. Flag timing as UNVERIFIED. |
| 2B Stage B says "5-min close above 09:15–09:20 OR high" | **Internally impossible** because close is within the same range. Corrected to OR=09:15–09:19 and 09:20:02 close. |
| 2C CPR snippet formula is non-standard (`bc=H+L`, `tc=P−bc/2`) | Use standard corrected CPR: `BC=(H+L)/2`, `TC=2P−BC`. CPR remains rank-only. |
| 2B composite uses min/max normalization; 2C mandates rank(pct=True) | Use 2C rank-based normalization, preserving 2B weights and directions. |
| 2B says 5-day RS "vs NIFTY+sector"; ORRS/sector breadth already handle sector | Implement 5-day RS as beta-adjusted excess vs NIFTY; sector RS is separate. Flag ambiguity. |
| 2A records only IEQ; 2B POIR needs buy/sell quantities at equilibrium | POIR is NaN unless B/S at equilibrium is captured; NaN weight is renormalized out. |
| 2D truncated after Q6 | 2D decision rows/sources unavailable; validation protocol above uses available 2D Q1–Q6 only. |

## 11. Open questions for the developer

- Exact Upstox instrument keys for all 9 sectoral indices — download instruments JSON and filter `segment=NSE_INDEX` before hard-coding. **UNVERIFIED.**
- FYERS dividend-adjustment policy; Shoonya depth/limits/adjustment. **UNVERIFIED.**
- Final pre-open IEQ snapshot timing: 09:07:59 vs 09:08:00 vs 09:12; log for 5 sessions. **UNVERIFIED.**
- Does Upstox Corporate Actions API have multi-year history? If not, archive RSS daily. **UNVERIFIED.**
- Are pre-open equilibrium buy/sell quantities available from Upstox? If not, POIR cannot be computed as specified.
- Confirm corrected Stage B OR definition (09:15–09:19 vs 09:15–09:20) with downstream engine.
- TA-Lib Python 3.14 ARM64 wheel availability; `polars-talib` ARM64 availability. **UNVERIFIED.**
- Exact `numba`, `msgspec`, DuckDB and vectorbt versions to pin.
- Slippage multiplier for 5-level depth during 09:15–09:30: 1.5× is practitioner heuristic, not calibrated.
- Post-Sep-2026 pre-open session for equity derivatives predictive power. **UNVERIFIED gap.**
- 2D decision rows and sources are missing; recover before final sign-off.

## 12. Consolidated sources

| # | Source | Chunk(s) |
|---|---|---|
| S01 | Upstox V3 Historical Candle API — https://upstox.com/developer/api-documentation/v3/get-historical-candle-data/ — PRIMARY | 2A |
| S02 | Upstox Historical Data overview — https://upstox.com/developer/api-documentation/historical-data/ — PRIMARY | 2A |
| S03 | Upstox Intraday Candle V3 — https://upstox.com/developer/api-documentation/v3/get-intraday-candle-data/ — PRIMARY | 2A |
| S04 | Upstox API Overview / Analytics Token — https://upstox.com/developer/api-documentation/ — PRIMARY | 2A |
| S05 | Broker API comparison — https://stocksdeveloper.in/documentation/supported-brokers/api-comparison/market-data/ — SECONDARY | 2A |
| S06 | Upstox Community: adjusted closing prices — SECONDARY | 2A |
| S07 | Upstox Community: split/bonus only — SECONDARY | 2A |
| S08 | Upstox Community: candle adjustment semantics V3 — SECONDARY | 2A |
| S09 | Upstox Community: 1-min OHLC inaccuracy at 09:15 — SECONDARY | 2A |
| S10 | FYERS API plans/rate limits — https://fyers.in/api/docs/plans-and-rate-limits/ — PRIMARY | 2A |
| S11 | Angel One SmartAPI rate-limit thread — https://smartapi.angelone.in/ — SECONDARY | 2A |
| S12 | NSE historical membership — https://github.com/aditya-jha/nse-historical-membership — SECONDARY derived from NSE circulars | 2A, 2B |
| S13 | NSE Corporate Actions RSS — https://nsearchives.nseindia.com/content/RSS/Corporate_action.xml — PRIMARY | 2A |
| S14 | NSE UDiFF bhavcopy — https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv.zip — PRIMARY | 2A |
| S15 | jugaad-data — https://hysenlabs.com/jugaad-data/ — SECONDARY | 2A |
| S16 | NSE Pre-open Session FAQ — https://nsearchives.nseindia.com/content/fo/FAQ_Preopen_Session.pdf — PRIMARY | 2A |
| S17 | Upstox Market Data Feed V3 — https://upstox.com/developer/api-documentation/v3/market-data-feed/ — PRIMARY | 2A |
| S18 | Upstox CAS Market Data — https://upstox.com/developer/api-documentation/v3/cas-market-data/ — PRIMARY | 2A |
| S19 | Parquet row-group sizing — https://parquet.apache.org/docs/file-format/configurations/ — SECONDARY | 2A |
| S20 | TradingView community note on CPR scripts — URL not supplied — SECONDARY practitioner | 2B |
| S21 | Strota Research, "Big gaps don't sustain", NSE F&O 11,212 observations — URL not supplied — SECONDARY | 2B |
| S22 | Strota Research, gap fade backtest — URL not supplied — SECONDARY | 2B |
| S23 | Kirubakaran Rajendran, NIFTY 25-year gap study — URL not supplied — SECONDARY | 2B |
| S24 | Quantsapp, narrow CPR breakout NIFTY backtest — URL not supplied — SECONDARY vendor backtest | 2B |
| S25 | SSRN, Wang & Gangwar, intraday breakout NSE — PRIMARY academic; p-values 0.45–0.50 | 2B |
| S26 | ScienceDirect, Tripathi & Dixit, order imbalance Indian evidence — PRIMARY peer-reviewed | 2B |
| S27 | NSE Indices Industry Classification Guideline — PRIMARY | 2B |
| S28 | Trade-Ideas, Relative Volume Explained — SECONDARY practitioner | 2B |
| S29 | Alice Blue, stock selection for intraday — SECONDARY practitioner | 2B |
| S30 | IndiaBulls Securities, intraday checklist — SECONDARY practitioner | 2B |
| S31 | OpenAlgo / PatternsRadar, circuit/ASM/F&O ban — SECONDARY practitioner | 2B |
| S32 | Economic Times, Tuesday expiry shift — SECONDARY news | 2B |
| S33 | Zenodo / NSE intraday volatility U-shape — PRIMARY working paper | 2B |
| S34 | Stoxra, pre-market data — SECONDARY practitioner | 2B |
| S35 | Multibagg.ai, pre-open anomaly — SECONDARY practitioner | 2B |
| S36 | RealBacktesting, call auctions — SECONDARY practitioner | 2B |
| S37 | 5paisa / Quantzee ORB comparisons — SECONDARY practitioner | 2B |
| S38 | NSE Archives / NiftyIndices sectoral methodology — PRIMARY | 2B |
| S39 | Polars 2.0 pre-release / announcement — https://pola.rs — PRIMARY | 2C |
| S40 | Polars `Expr.ewm_mean`, `join_asof`, `group_by_dynamic` docs — https://docs.pola.rs — PRIMARY | 2C |
| S41 | conda-forge `libta-lib` v0.6.4 linux-aarch64 — PRIMARY | 2C |
| S42 | TA-Lib PyPI/conda metadata — PRIMARY | 2C |
| S43 | pandas-ta supply-chain risk / pandas-ta-classic — SECONDARY | 2C |
| S44 | tulipy dead status — SECONDARY | 2C |
| S45 | numba ARM64 support — SECONDARY | 2C |
| S46 | msgspec Struct layout / O(1) lookup — SECONDARY | 2C |
| S47 | Cross-sectional rank/winsorization methodology — SECONDARY | 2C |
| S48 | Muhurat Trading 2026 timings — SECONDARY news | 2C |
| S49 | NSE pre-open timeline 09:08–09:12 equilibrium — SECONDARY | 2C |
| S50 | Polars parallelism `POLARS_MAX_THREADS` — SECONDARY | 2C |
| S51 | 2D validation sources: pre-registration/checksum, DSR, PBO/CSCV, White Reality Check/SPA, block bootstrap, point-in-time hazards, vectorbt — 2D cites [1]–[14]; URLs not fully present in pasted chunk | 2D |
