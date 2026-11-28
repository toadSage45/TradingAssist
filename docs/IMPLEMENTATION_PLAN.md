# TradeAssist — Exhaustive Implementation Plan

**System:** `nse-alpha-engine`, a hybrid neuro-symbolic, AI-assisted NSE intraday trading system (internal codename from the research)
**Source:** Gemini research report "Architectural Refinement and Production Master Prompt for an Agentic AI and RAG-Powered NSE Intraday Trading System" (shared 2026-11-27)
**Plan date:** 2026-11-27 · **Revised:** 2026-11-28 (Phase 0A, 0B, Phase 1 and Phase 2 research incorporated) · **Language:** Python 3.14 · **Target:** personal account, white-box, < 10 orders/sec (no exchange algo registration)

> This plan turns the research's six-phase prompt suite into a buildable engineering program. It also adds the parts the research leaves out: a verification step for its regulatory facts, order-state and crash recovery, paper and shadow trading, a dashboard with human approval, operations, and go-live gates. Everything in the research is kept. Where this plan departs from it, the change is labelled **[DEVIATION]** with the reason, and anything the research doesn't cover is labelled **[ADDED]**.

### Revision log

| Date | Change |
|---|---|
| 2026-11-27 | First version, from the Gemini system research |
| 2026-11-28 | **Phase 2 implemented (code):** pure-Python factor library in `domain/screener` (Wilder ATR matches TA-Lib to 1e-9, CPR, NR7, BB-bandwidth pct, CLV, POIR variants, calendar-bucketed RVOL with auction haircut, ORRS, C1 direction and C2 regime rules), rank composite with NaN renormalisation, Stage A/B funnel with per-symbol reasons (1.4 ms for 200 symbols), corporate-action back-adjustment, Upstox History V3 client, Hive Parquet lake with DuckDB idempotent upserts (API bars beat WebSocket bars), data-quality checks vs NSE bhavcopy, sector map from NSE constituent files, point-in-time universe by ISIN, nightly state builder with a truncation-equivalence (no-lookahead) test, msgspec state hand-off, migration 0005 `screener_runs`, validation primitives (pre-registration, block bootstrap, rank-IC, DSR, walk-forward, MFE/CLV target). **Split:** Polars/DuckDB/numba stay on the research node; Stage A/B run pure-Python on the execution node. **Decisions:** sector gap = median gap of the sector's universe members; Consumer Durables has no Upstox index key → NIFTY 50 candle; VWAP distance scored in trade direction. **Gate still open:** 3-year backfill (`scripts/backfill_history.py`), the historical PIT seed (D04) and the Phase 6 validation run. |
| 2026-11-28 | **Phase 1 completed (code):** document pipeline (pypdfium2 triage → pdfplumber text/tables → RapidOCR on pages that need it, max 3), heading-aware chunking, research DB chain `alembic -n research` (pgvector `halfvec(768)`, FTS, scorecards, LLM logs, caches), fastembed bge-base + exact hybrid retrieval with RRF, Tier 2 over plain HTTP (Groq → Gemini → Ollama; quota guard, one guardrail retry, JSONL cassettes, `est_cost_usd = 0` enforced by a CHECK constraint), Upstox FII/DII + pre-open V3 adapter, scorecard/manifest contract + Valkey/snapshot/exec-Postgres hand-off with a fail-closed reader (migration 0004), morning pipeline with Clock deadlines (08:40 / 09:05 / 09:12) and all four SimClock replays, stage 0 pre-cache, stage 5 intraday Tier 0 loop on the collector, evaluation harness. **Deviations:** docling not installed (needs PyTorch on an 8 GB PC); vendor LLM SDKs replaced by HTTP through the allow-list; the calendar is derived from `rss_ledger`. **Phase 1 gate still open:** a real-morning dry run (needs the OCI node + Upstox token, D03) and ≥ 95% veto recall on the D02 gold set. |
| 2026-11-28 | **Phase 1 started — compliant data layer:** host allow-list enforced at the httpx transport (NSE website / `api.bseindia.com` unreachable by construction), Clock-native limiter/breaker/retry (replaces aiolimiter/purgatory/tenacity), parsers for all 7 official NSE/BSE RSS feeds, always-on collector (`apps/collector`, migration 0003 `rss_ledger` + `collector_polls`), gap detection → `calendar_state`, issuer directory (NSE feeds carry **legal names, not symbols**; BSE feeds carry scrip codes → ISIN via Dhan's BSE rows), derived board-meeting calendar with postponement overwrite, corporate-action ex-date vetoes, F&O ban list (date-checked) + participant-OI parsers, FII regime (FULL/OI_ONLY), Tier 0 rules + hard-veto aggregator tuned on ~890 real filings. **Live findings:** NSE `Board_Meetings.xml` held 3 items and BSE's 7 (today only), so polling cadence matters more than R1 assumed. The calendar is derived from `rss_ledger` instead of a separate `board_meetings` table. |
| 2026-11-28 | **Phase 0 implemented (0.1–0.17):** clock/scheduler, rules + calendar (2024–2027), settings, money/charges, audit chain, event bus, tri-layer halt latch, watchdogs + bounded SIGTERM shutdown, logging/metrics, token vault, broker contract + paper gateway, ISIN-keyed instrument master (parsers, gate, diff, migration 0002), Dockerfile/compose/systemd, CI gates 1–5, coverage gate, ADR-001…014, `VERIFICATION_LOG.md`, `broker_limits.yaml`. Calendar is fully owned YAML (no pandas_market_calendars). |
| 2026-11-28 | **Phase 0A (engineering foundations) research incorporated:** §6 tech stack rewritten with pinned versions; §7 changed to a hexagonal `src/tradeassist/` layout with a path-mapping table; Phase 0 expanded (0.1–0.17); Phase 9 rewritten; decisions D6/D9 updated, D12–D14 added; Redis → Valkey, APScheduler → custom AsyncScheduler, Fernet → AES-GCM, uvloop off; coverage thresholds raised; Appendix F added (ADR register and review notes). |
| 2026-11-28 | **Phase 0B (regulatory verification) incorporated:** §3 register resolved (tick size corrected, CAS v2 from 2026-12-07 found, NSE website ToS bans scraping, login automation is broker-specific); §8 timeline rewritten for CAS v2 and the new pre-open; Phase 1.2 switched to broker APIs + official RSS/archive files; Phase 5.6 EOD scheduler now derives times from the broker's MIS cutoff; Phase 0.3/0.6, 2.3, 4, 5, 6, 10 updated; D1/D2/D14 updated, D15 added; Appendices A, C, D rewritten; Appendix G added. |
| 2026-11-28 | **Phase 1 research (chunks 1A–1F, compiled) incorporated:** Phase 1 rewritten (compliance-tiered data sources, 5-stage schedule, permissive PDF/OCR stack, bge-base + Postgres FTS + exact pgvector, 3-tier zero-budget scoring, extended scorecard, derived results calendar); **zero-budget infrastructure**: OCI Always Free execution node + home-PC research node, sops+age secrets, OCI retention-locked audit archive, R2/B2 backups, free monitoring; Phase 9 rewritten; D6/D7/D8/D9/D13 resolved or updated; R25–R27 added; Appendix H added. 1A/1B ran on the pre-compliance wording, so website-API sources stay behind D15. |
| 2026-11-28 | **Research chunk 1A-bis incorporated:** D15 settled = (a), compliant sources only; D2 = Upstox (Analytics Token); Phase 1.1/1.2 rewritten (NSE+BSE official RSS incl. board meetings, Upstox pre-open/FII-DII/news/fundamentals, always-on RSS collector on OCI, calendar-uncertainty rule); `curl_cffi` removed; `api.bseindia.com` confirmed prohibited; R28 added; Appendix C and H updated. |
| 2026-11-28 | **Phase 2 research (chunks 2A–2D, compiled) incorporated:** Phase 2 rewritten (Upstox history + local corporate-action adjustment + PIT universe by ISIN + Parquet/DuckDB lake + data-quality checks; factor table with gap 0.75–2.50% + sector agreement, CPR demoted, compression as a rank factor, time-of-day RVOL, ORRS, India-VIX regime; Stage B → 6–8 using first-candle direction; rank composite; validation protocol with pre-registration, bootstrap, walk-forward, holdout); 8 corrections to the report (Appendix I); R29 added. |

---

## Table of contents

1. [What we are building](#1-what-we-are-building)
2. [Non-negotiable design laws](#2-non-negotiable-design-laws)
3. [Research-claim verification register (do this first)](#3-research-claim-verification-register-do-this-first)
4. [Decisions you need to make](#4-decisions-you-need-to-make)
5. [Target architecture](#5-target-architecture)
6. [Tech stack](#6-tech-stack)
7. [Repository layout](#7-repository-layout)
8. [Daily lifecycle timeline (IST)](#8-daily-lifecycle-timeline-ist)
9. [Phase 0 — Foundations](#phase-0--foundations-added)
10. [Phase 1 — Pre-market ingestion & hybrid RAG catalyst engine](#phase-1--pre-market-ingestion-akamai-resilient-nse-client--hybrid-rag-catalyst-engine)
11. [Phase 2 — Multi-factor screener & watchlist funnel](#phase-2--multi-factor-quantitative-screener--watchlist-funnel)
12. [Phase 3 — Deterministic SMC & price-action state machine](#phase-3--deterministic-non-repainting-smc--price-action-state-machine)
13. [Phase 4 — Decision orchestrator & bounded LLM gate](#phase-4--decision-orchestrator--bounded-llm-sanity-gate)
14. [Phase 5 — Risk engine, broker adapters, CAS-aware execution](#phase-5--friction-adjusted-risk-engine-broker-adapters--cas-aware-execution-router)
15. [Phase 6 — Walk-forward backtester, EOD reconciliation, reflection loop](#phase-6--walk-forward-backtester-eod-netting-auditor--episodic-reflection-loop)
16. [Phase 7 — Paper trading & shadow mode](#phase-7--paper-trading--shadow-mode-added)
17. [Phase 8 — Dashboard, alerts, human-in-the-loop, AI copilot](#phase-8--dashboard-alerts-human-in-the-loop--ai-copilot-added)
18. [Phase 9 — Deployment, operations & observability](#phase-9--deployment-operations--observability-added)
19. [Phase 10 — Go-live graduation](#phase-10--go-live-graduation-added)
20. [Testing strategy](#20-testing-strategy)
21. [Risk register](#21-risk-register)
22. [Milestones & estimated schedule](#22-milestones--estimated-schedule)
23. [Appendices: constants, formulas, endpoints, checklists](#23-appendices)

---

## 1. What we are building

An intraday trading system for NSE cash equities, with an optional extension to F&O, that:

1. **Before the open (08:00–09:15 IST)** logs in to the broker, checks compliance, scrapes NSE's pre-open, corporate-filing, FII/DII and participant-OI data, and uses RAG over filings to produce a per-symbol **CatalystRegimeScorecard**.
2. **Screens** about 200 F&O-eligible stocks with deterministic factors (gap with sector agreement, ATR%, liquidity, compression, time-of-day RVOL, relative strength, first-candle direction) and narrows them to 6–8 by 09:20 (Phase 2, revised from research).
3. **Detects setups** with a deterministic, non-repainting Smart Money Concepts state machine (swings, BOS/ChoCh, FVG, Order Blocks, liquidity sweeps, VWAP bands) across 15m/5m/1m.
4. **Decides** through a deterministic confluence scorer plus a strictly bounded LLM sanity check that only looks at breaking news.
5. **Sizes and executes** with friction-aware sizing on the 2026 cost model, portfolio heat limits, a kill switch, and SEBI-compliant order routing (static IP, under 10 OPS, no naked market orders, a modification budget). It also enforces the post-Aug-2026 Closing Auction Session (CAS) square-off schedule.
6. **Learns after the close** through reconciliation against contract notes, a walk-forward backtester, and an episodic trade memory that updates win-rate priors but never touches risk limits.
7. **[ADDED]** Gives you a dashboard, Telegram alerts, an approve/reject flow for each trade (assisted mode), and a read-only AI copilot that explains its decisions.

**Operating modes**, each one gated by the one before:
`BACKTEST → PAPER (live data, simulated fills) → SHADOW (live signals, no orders, compared with paper) → ASSISTED (each order needs human approval) → AUTO (bounded autonomy)`

---

## 2. Non-negotiable design laws

These come from the research's "Prompt 0" constitution, tightened where noted. They go into `AGENTS.md` at the repo root, imported by a thin `CLAUDE.md` (Phase 0, task 0.1).

| # | Law | Enforcement mechanism |
|---|-----|----------------------|
| L1 | **No LLM math.** Indicators, SMC geometry, sizing, stops and costs are deterministic Python (polars/numpy/numba/pydantic). | `src/agents/` and `src/rag/` may not import from `src/risk` or `src/execution` (enforced with `import-linter` contracts). LLM outputs are enums plus bounded floats only. |
| L2 | **The LLM is never on the tick path.** The hot loop reads cached scorecards from Valkey (<2 ms). If the LLM/RAG path fails, the system runs in `NEUTRAL_TECHNICAL_ONLY` mode. | **[DEVIATION — stronger]** The research allows a 750 ms inline LLM call in Phase 4. This plan computes news verdicts **event-driven, ahead of time**, whenever a filing arrives, so the hot path only does lookups. The 750 ms inline call stays as an optional fallback behind a feature flag. |
| L3 | **Static IP pre-flight** before any order, modify or cancel request. | `verify_static_ip()` runs at startup and every 15 min. On a mismatch, order routing is locked. |
| L4 | **Daily session lifecycle.** Tokens are valid for the trading day only and stored encrypted. | `SessionManager` with expiry checks. Startup refuses to proceed with a stale token. |
| L5 | **Under 10 OPS.** A token bucket caps orders at 8.0/s per segment. | A single `OrderGateway` chokepoint. No other code path can reach broker order endpoints. |
| L6 | **No naked MARKET orders.** Use marketable limit (LTP ± k·tick) or broker-native MPP only. | Adapter-level assertion plus a unit test that greps payloads. |
| L7 | **Modification budget.** At most 20 modifications per order and 800 per rolling hour. Trailing happens only on closed 1m/5m candles and only after price moves ≥ 0.5·ATR. | `ModificationGovernor` counters persisted in Valkey. |
| L8 | **CAS-aware EOD.** Entry cutoffs and square-off times are split by the `is_cas_eligible` flag and the segment. | `EODScheduler` plus the risk-engine time gate. |
| L9 | **Friction gate.** Reject any trade with stop distance < 0.50% or round-trip friction > 0.20R. | `PositionSizer` returns typed rejection reasons. |
| L10 | **No TODOs or stubs.** Code is complete and type-annotated. All times are timezone-aware (UTC internally, `Asia/Kolkata` for sessions and logs) and come from the injected Clock. **Prices and money are integer paise** (updated by 0A). | ruff `TD`/`FIX`/`DTZ` rules, `mypy --strict`, `scripts/ast_guardrails.py` (bans wall-clock calls and MARKET). |
| L11 | **Phase gates.** No phase starts until the previous phase's pytest suite is green. | CI job per phase. Each phase is a milestone branch. |
| L12 **[ADDED]** | **Single source of truth for regulated constants.** Lot sizes, tax rates, cutoffs, tick sizes and broker limits live in a versioned `config/market_rules.yaml` with `effective_from` dates. They are never scattered as literals. | Loader validates with pydantic. The backtester picks rules **by trade date**, so 2025 data isn't costed with 2026 STT. |
| L13 **[ADDED]** | **Fail closed.** Unknown state (missing instrument flag, stale data, uncertain position) means no new entries. | Health monitor sets `TRADING_HALTED` with a reason. |
| L14 **[ADDED]** | **Audit everything.** Every signal, decision, order request/response and modification is appended to an immutable audit log. | Append-only Postgres table plus daily Parquet export. |

---

## 3. Research-claim verification register (do this first)

> **Updated 2026-11-28 with the Phase 0B verification report** ([`docs/research-reports/phase-0B.md`](research-reports/phase-0B.md)). Every regulated value in `config/market_rules.yaml` now comes from 0B, which cites SEBI/NSE circulars, the Finance Act 2026 and broker documentation. 0B numbers its claims V01–V35. The plan's original IDs are kept below with a pointer to the matching 0B item. Phase 0.17 copies this table into `docs/verification/VERIFICATION_LOG.md`.

| ID | Original claim | 0B result | Confirmed value / correction | 0B ref |
|----|----------------|-----------|------------------------------|--------|
| V01 | SEBI retail algo framework mandatory from 1 Apr 2026 | ✅ Confirmed | Circular CIR/2025/0000013 (4 Feb 2025); extended by CIR/2025/108 and CIR/2025/132; mandatory for all brokers from **2026-04-01** | V01 |
| V02 | Static IP: 1 primary + 1 secondary, ≤ 1 change per week | ✅ Confirmed + new rule | Family sharing allowed. Cloud VPS IPs allowed (Zerodha, FYERS, Angel, Upstox); Angel is **IPv4 only**. **New (BSE notice 2026-11-23):** brokers must collect a signed **"tech-savvy client" undertaking** before granting static-IP API access, and it waives exchange grievance recourse for losses from your own algo logic | V02, V03 |
| V03 | Read-only APIs don't need the static IP | ✅ Confirmed (5 of 6 brokers) | Exempt at Zerodha, Dhan, FYERS, Angel and Upstox (Upstox also has a read-only Analytics Token); Groww undocumented | V04 |
| V04 | 10 OPS threshold | ✅ Confirmed | ≤ 10 orders/sec per exchange-segment, measured on the broker server's clock second. Zerodha applies it account-wide, Angel caps at 9/s combined. Every API order is tagged as algo (Algo ID 99999) by the broker | V05 |
| V05 | No naked market orders | ✅ Confirmed, broker split | Zerodha/Upstox need a non-zero `market_protection`; Dhan/FYERS auto-convert to MPP; **Angel bans MARKET and IOC** for API orders. The design never sends MARKET anyway | V07 |
| V06 | CAS from 3 Aug 2026, CTS ends 15:15 for F&O stocks | ✅ Confirmed but **superseded** | **CAS v1** (2026-08-03 → 2026-12-06): F&O cash stocks stop at 15:15, auction 15:15–15:35. **CAS v2 from 2026-12-07:** continuous trading ends **15:30 for all cash stocks** again, auction 15:30–15:40 (±3% band, reference VWAP 15:15–15:30). New SL and iceberg orders are not allowed in the auction | V10, V11 |
| V07 | Broker MIS auto-square-off times | ✅ Confirmed for CAS v1, **will change** | Under v1: Zerodha 15:12/15:25 (CAS/non-CAS), Groww 15:05/15:20, Dhan 15:10/15:10, FYERS 15:05/15:20, Angel 15:10, Upstox 15:10/15:25. Brokers are expected to move CAS-stock cutoffs back to about 15:20–15:25 after 7 Dec, but **haven't published them yet**. Fees run from ₹0 (Angel) to ₹75+GST (Upstox) | V14 |
| V08 | F&O trades until 15:40 | ✅ Confirmed until 2026-12-06, then **changes** | From 2026-12-07: stock F&O and non-expiring index F&O trade until **15:45**; **expiring index F&O stops at 15:30** on expiry day; expiry settlement goes back to the 15:00–15:30 continuous-session VWAP | V12 |
| V09 | Lot sizes & expiry | ✅ Confirmed | NIFTY 65, BANKNIFTY 30, FINNIFTY 60, MIDCPNIFTY 120, NIFTYNXT50 25 (semi-annual review); NSE expiries on **Tuesday**, holiday → previous trading day; weekly only on NIFTY | V15, V17 |
| V10 | STT rates | ✅ Confirmed + history | Intraday equity 0.025% (sell) unchanged. Futures 0.0125% → 0.02% (2024-10-01) → **0.05%** (2026-04-01). Options (sell premium) 0.0625% → 0.10% → **0.15%**. Exercised options 0.125% → **0.15%** of intrinsic value | V19 |
| V11 | Exchange charges | ✅ Confirmed + detail | Flat since 2024-10-01. Totals unchanged: cash **0.00307%**, futures 0.00183%, options 0.03553% of premium. From 2026-03-01 these split into a transaction charge plus IPFT ₹0.01/crore | V20 |
| V12 | Stamp duty | ✅ Confirmed | Buy side only: intraday 0.003%, delivery 0.015%, futures 0.002%, options 0.003% | V22 |
| V13 | Tick size 0.05 (research) | ❌ **Corrected** | From 2025-04-15, cash and stock futures use 6 price bands: < ₹250 → 0.01, ₹250–1,000 → 0.05, ₹1,000–5,000 → 0.10, ₹5,000–10,000 → 0.50, ₹10,000–20,000 → 1.00, > ₹20,000 → 5.00. Reviewed monthly. Index futures 0.05/0.10/0.20; options 0.05 (stock options < ₹250 reportedly 0.01). **Always read the instrument master's tick** | V27 |
| V14 | Broker rate/modification limits | ✅ Confirmed + detail | See Appendix D | §F |
| V15 | DhanHQ v2.6 features | ✅ Mostly confirmed | CAS Live Feed, kill-switch API, 20/200-level depth, expired options data confirmed; **Data API ₹499+GST per 30 days**. `/data/newsheadline` not confirmed | §F |
| V16 | FYERS `isCasEligible` and CAS states | ✅ Confirmed | `isCasEligible` in the symbol master; CAS states `CAS_START`, `CAS_MKT_ORD_RESTRICT` | §F |
| V17 | NSE website endpoints live | ✅ Live, but ❌ **ToS prohibits scraping** | `/api/*` endpoints work behind Akamai, but NSE's Terms of Use (sections 8, 13, 19) **forbid automated copying, storing, reverse engineering and proxy caching**. The official licensed feeds cost ₹1–52 lakh a year. **Changes Phase 1 (see D15)** | V31, V32, V33 |
| V18 | Upstox promo; funds offline 00:00–05:30 | ✅ Confirmed | ₹10/order API promo until **2026-12-31** (not for GTT) | V24, §F |
| V19 | Zerodha ₹40/order shortfall rule | ✅ Confirmed (F&O only) | Applies when the account has a negative balance or a cash-collateral shortfall over ₹5 lakh | V24 |
| V20 | Automated TOTP login permitted | ⚠️ **Broker split** | **Prohibited:** Zerodha (ToS), Upstox (manual approval required). FYERS needs daily OAuth+2FA. **Officially supported:** **Dhan** (`generateAccessToken` with PIN + TOTP) and **Angel One** (`loginByPassword` with TOTP). Token expiry: Zerodha 06:00, Upstox 03:30, FYERS 06:30, Angel 00:00, Dhan 24 h | V06 |
| V21 | MIS leverage "5×" | ✅ Confirmed as a cap | Per-stock VaR+ELM, minimum 20% upfront margin, so **at most 5×** and lower on volatile stocks. All five brokers have margin APIs | V29 |

**New facts 0B surfaced (not in the original register):**
- **Pre-open changed on 2026-09-07:** 09:00–09:05 limit+market orders; 09:05–09:10 limit-only with a **random close between 09:08 and 09:10**; matching 09:10–09:12; buffer 09:12–09:15. Since 2025-12-06 pre-open also covers current-month futures. The pre-open equilibrium is only final at about **09:12**, so Stage A moves from 09:08:30 to **09:12:30** (§8, Phase 2).
- **Order-to-trade ratio (OTR) surveillance applies to retail API orders** (NSE/SURV/74008): fees from 2 to 25 paise per order once the daily ratio is above 50:1; ₹20,000 penalty if a symbol's monthly ratio stays above 500 for 3 months; ₹20,000/day and an algo stop for more than 10,000 **modifications that change nothing**. Phase 5 adds an OTR monitor and bans no-op modifications.
- **Kill-switch APIs:** Dhan, FYERS and Upstox have them; **Zerodha (web console only) and Angel don't**. On those two, the internal cancel-all-and-flatten routine is the only kill switch.
- **GST base** = brokerage + exchange charge + IPFT + clearing charges + SEBI fee (never STT or stamp duty). FYERS Standard passes F&O clearing charges through.
- **Price bands:** non-F&O stocks have fixed ±2/5/10/20% bands (published in `sec_list.csv`); F&O stocks have a dynamic ±10% band that widens in 5% steps after a cooling-off period.
- **EOD netting:** same-day buy and sell in one ISIN is taxed as intraday whatever the product tag. An unclosed intraday short goes to T+1 auction.
- **Tax:** the Income-tax Act 2025 applies from tax year 2026-27. Intraday equity is speculative business income (loss carried forward 4 years); turnover = sum of absolute trade P&L; digital audit threshold ₹10 crore.
- **Holidays:** 2026 is confirmed (only 2026-12-25 remains). **NSE's 2027 calendar isn't published yet** (expected mid-December 2026); third-party 2027 lists are provisional.
- **Official NSE data** costs ₹1 lakh/year (EOD) to ₹51.9 lakh/year (tick-by-tick), so **broker APIs are the only zero-budget compliant real-time source**.

**Re-check schedule:**
- **Early December 2026:** each broker's post-CAS-v2 MIS cutoff times (V07), and the NSE 2027 holiday circular.
- **January 2027:** Upstox brokerage after the promo ends.
- **Monthly:** exchange-circular review (CAS scope, tick bands, fees).
- **Quarterly:** full re-verification of V04–V11 and V14.

**Internal inconsistencies in the original research (resolved):**
- The friction threshold is 0.18R in one place and 0.20R in another. **Decision:** hard reject above 0.20R and warn above 0.18R; both configurable.
- Risk per trade is 1% in one place and 0.75% in another. **Decision:** 0.75% default; 0.25–0.5% during the first live month.
- F&O MIS square-off of 15:24 left too small a margin. **Decision:** derive every square-off time from the chosen broker's published cutoff minus a safety margin (Phase 5.6), not from fixed clock times.
- The BOS/ChoCh state machine had no transition out of `RANGING`. Phase 3 specifies one.

---

## 4. Decisions you need to make

Each has a recommendation, so work can start on the defaults.

| # | Decision | Options | Recommendation |
|---|----------|---------|----------------|
| D1 | **Execution broker** (static IP, orders) | Zerodha Kite, DhanHQ, FYERS, Angel One, Upstox | **[Updated by 0B + zero budget]** Shortlist: **Angel One** (all APIs free, official TOTP login, ₹0 auto-square-off fee; no kill-switch API, 9 OPS), **Upstox** (all free, kill-switch API; manual morning approval) or **Dhan** (free orders, TOTP, kill switch; data is paid). Zerodha is ruled out (₹500/mo for data, login automation prohibited). Phase 1 research (1F) adds **Shoonya** (₹0 API, ₹5/order intraday) and ranks Upstox/Shoonya first. **Shoonya isn't in the 0B verification yet** (static IP, login automation, kill switch, MIS cutoffs), so verify it before choosing. Build **one adapter first**. See Appendix D. |
| D2 | **Market-data broker** | DhanHQ Data (₹499/30 days), Upstox (free), Angel One (free), FYERS Standard (free) | ✅ **[Decided by 1A-bis] Upstox** (₹0): Full Quotes V3 + WebSocket V3 with **pre-open IEP/IEQ fields**, FII/DII API, news API, fundamentals and corporate actions. Uses the **read-only Analytics Token** (1 year), so no daily login is needed for data. The execution broker (D1) can differ. |
| D3 | **Universe** | Cash equities only, or also F&O | **Cash equities (MIS) only for v1.** F&O comes after go-live (Phase 11 backlog). Costs, margin and expiry logic are much more complex. |
| D4 | **Capital & risk** | — | Fill in `E` (equity) and the risk fraction. Default 0.75%/trade, 2.25R heat, −2.5R daily stop. |
| D5 | **Autonomy target** | Assisted only, or bounded auto | Build both. Stay in **Assisted** for at least 4 weeks live. |
| D6 | **Hosting** | AWS Mumbai, OCI Always Free, home ISP static IP | ✅ **[Resolved by Phase 1 research, zero budget]** **OCI Always Free, Mumbai** (`VM.Standard.A1.Flex` ARM64, 2 OCPU / 8–12 GB, Reserved Public IPv4, PAYG account with ₹1 budget alert), ₹0/month. Fallback: home PC + ISP static IP (₹100–600/month). |
| D7 | **LLM provider** | Claude, free tiers, local | **[Updated, zero budget]** Three tiers: rules → local FinBERT → **Groq free → Gemini free → local Ollama**. **Claude Haiku 5.5** (≈ ₹14/month) is wired in as an optional backend, **off** under the zero-budget rule. Model IDs are configurable. |
| D8 | **Embeddings** | bge-large, bge-base, bge-small | **[Updated]** **`BAAI/bge-base-en-v1.5` int8 ONNX via fastembed** (768-dim, CPU); bge-small if the PC has 8 GB RAM. |
| D9 | **Vector store** | Qdrant, pgvector | ✅ **pgvector in the research Postgres** (home PC): `halfvec(768)`, B-tree `(symbol, published_at)` + exact search; HNSW only if cross-stock historical search is added. Sparse = Postgres FTS. (ADR-008, updated.) |
| D10 | **Agent framework** | LangGraph (research), plain asyncio pipeline | **[DEVIATION]** **Plain typed async pipeline** for Phase 4. The decision graph is three fixed nodes with no LLM-driven branching, so LangGraph adds a dependency and latency without benefit. Use the Anthropic SDK's `messages.parse()` with Pydantic models for structured output. LangGraph can be added later if real multi-step agent branching appears. |
| D11 | **Dashboard stack** | Streamlit, FastAPI + React | **FastAPI (REST + WebSocket) + React/Vite + TradingView Lightweight Charts** (open source). Streamlit is fine for an internal v0. |
| D12 | **Python version & core stack** | 3.12 / 3.13 / 3.14 | ✅ Decided by 0A: **CPython 3.14**, with the full stack in §6 (ADR-001…014, Appendix F). |
| D13 **[from 0A, resolved]** | **Research-node hosting** | AWS, Indian VPS, home machine | ✅ **Your home PC** (₹0). It must run about 07:45–09:15 on trading days plus the 20:30 pre-cache; not needed during market hours (the intraday loop uses RSS and can run on OCI). Joined to OCI over Tailscale. |
| D14 **[from 0A, resolved by 0B]** | **Morning login automation** | Automated TOTP, assisted login | ✅ **Per broker:** automated TOTP only where officially supported (**Dhan, Angel One**). Zerodha and Upstox prohibit it; FYERS needs daily OAuth+2FA, so those use the Telegram assisted login. Keep assisted login working for every broker in case rules tighten. |
| D15 **[from 0B, settled by 1A-bis]** | **Data-sourcing policy** (NSE and BSE website terms ban scraping) | (a) broker APIs + official RSS/published files; (b) also website APIs; (c) broker APIs only | ✅ **(a).** 1A-bis found compliant ₹0 sources for every dataset: NSE+BSE official RSS (incl. board meetings), NSE published files, and Upstox APIs (pre-open, FII/DII, news, fundamentals). **No website-API client is built; `curl_cffi` removed.** The remaining gaps (no announcement archive, no XBRL index) have explicit degraded behaviour (Phase 1.1). |

---

## 5. Target architecture

### 5.1 Logical layers (neuro-symbolic boundary)

```
┌────────────────────────── PROBABILISTIC (LLM) ZONE ──────────────────────────┐
│  rag/: filing PDF extraction → chunk → embed (bge) → pgvector + BM25         │
│  agents/catalyst_scorer: Claude → CatalystRegimeScorecard (enums, bounded)   │
│  agents/news_verdict: on NEW filing → LLMAuditVerdict (precomputed)          │
│  agents/reflection: post-market → episodic memory                            │
│  copilot/: read-only Q&A over audit log + memory                             │
└───────────────┬──────────────────────────────────────────────────────────────┘
                │  writes ONLY typed, cached artifacts → Valkey (catalyst:{date}:{sym}, verdict:{date}:{sym})
                ▼
┌────────────────────────── DETERMINISTIC (SYMBOLIC) ZONE ─────────────────────┐
│ ingestion/ → marketdata/ (ticks→bars) → screener/ → smc/ state machines      │
│        → decision/ (enrich → score → [read precomputed verdict]) → risk/     │
│        → execution/ OrderGateway (static-IP, OPS limiter, mod governor,      │
│          marketable-limit synth) → BrokerAdapter → broker                    │
│ eod/ scheduler · portfolio_guard kill switch · reconciliation                │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 Physical topology (two nodes)

```
        RESEARCH NODE (home PC, dynamic IP)                EXECUTION NODE (OCI Always Free A1, Reserved IPv4)
 ┌──────────────────────────────────────────┐          ┌──────────────────────────────────────────────┐
 │ NSE RSS/archive fetcher (httpx)          │          │ session manager (daily login)                │
 │ RAG indexer + tiered catalyst scoring    │  Valkey  │ market-data WS client (data broker)          │
 │ backtester / walk-forward                │◄────────►│ bar builder → screener → SMC → decision      │
 │ reflection agent, copilot                │(Tailscale)│ risk engine → OrderGateway → exec broker     │
 │ dashboard backend (optional here)        │          │ EOD scheduler, kill switch, audit writer     │
 └──────────────────────────────────────────┘          └──────────────────────────────────────────────┘
   research Postgres 18.7 + pgvector                  OLTP Postgres 18.7 + Valkey 8.1 (on exec node)
   local Ollama, Parquet lake, PDFs on disk           audit log → daily Parquet → OCI Object Storage (retention lock)
```

- Both nodes can be one machine at first (the execution node). The split matters mostly because of the **weekly IP change limit**: development work must never need the whitelisted IP.
- Valkey is the only hot-path dependency between them. If Valkey is unreachable, the execution node falls back to `NEUTRAL_TECHNICAL_ONLY` with a local snapshot.

### 5.3 Core event flow (intraday)

```
WS tick → BarAggregator(1m) → [1m closed] → resample 3m/5m/15m → SymbolSMCStateMachine.update()
   → TradeSetupCandidate → DecisionPipeline:
        1 fast_context_enrichment (Valkey scorecard, sector align, L2 imbalance, time & stop gates)
        2 confluence_scorer (0–100, gate ≥ 70)
        3 news_verdict lookup (precomputed; optional bounded inline call)
   → ExecutionDecision → PositionSizer (friction-aware) → PortfolioGuard (heat, sector, DD)
   → [ASSISTED: approval request → user approves within TTL] → OrderGateway → broker
   → order updates (broker order socket) → OrderStateMachine → PositionBook → Trailing manager (candle-close only)
```

### 5.4 Internal messaging

- In-process: the Phase 0.9 `TypedEventBus` (typed events, four bounded priority queues: kill/risk/fill events preempt orders, which preempt market data and then telemetry).
- Cross-process: Valkey Streams (`events:signals`, `events:orders`, `events:alerts`) so the dashboard and Telegram bot can subscribe without touching the trading loop.

---

## 6. Tech stack

> **Updated 2026-11-28 from the Phase 0A research report.** The version numbers come from that report. I haven't checked them against PyPI yet, so treat them as targets. When Phase 0 is implemented, `uv lock` resolves the real versions and is the source of truth. If a pin doesn't exist, I'll use the latest stable release and note it in the ADR. One version to check is **anthropic 2.14.0**: the SDK version line the report gives is unusual, so it needs confirming.

| Concern | Choice | Node | Notes |
|---|---|---|---|
| Runtime | **CPython 3.14** (standard GIL build), `requires-python >=3.13,<3.15`; CI runs 3.13 and 3.14 | both | 3.14 is in bugfix support until Oct 2027. Free-threading (3.14t) rejected (slower single thread, untested broker SDKs). **[CHANGED]** **stdlib asyncio, no uvloop by default** (opt-in only after a benchmark shows a gain). |
| Packaging / tasks | **uv 0.13.10** with PEP 735 dependency groups (`execution`, `research`, `dev`); **just 1.59** as task runner | both | `uv sync --locked --group execution` builds the slim execution venv |
| Lint / types / architecture | **ruff 0.17.6**; **mypy 2.4.1 `--strict` + pydantic plugin** (Pyrefly optional in the IDE only); **import-linter 2.17**; custom `scripts/ast_guardrails.py` | dev | Ruff rules E,F,W,I,UP,B,SIM,ASYNC,DTZ,TD,FIX,S,TID,RUF,PERF,PIE,PT. `yaml` (PyYAML), `requests` and `time.sleep` are banned through TID251. The AST guard bans wall-clock calls outside `core/clock.py` and any `MARKET` order type. |
| Git hooks / secret scanning | pre-commit 4.7 + pre-commit-uv; **gitleaks 8.30** (or betterleaks) locally; **TruffleHog 3.99** in CI | dev | detect-secrets rejected (stale since 2024) |
| Config | **pydantic 2.14 + pydantic-settings 2.16** (custom sops/age secrets source); **ruamel.yaml 0.19 (YAML 1.2)** | both | PyYAML parses unquoted `15:15` as the integer 915 (YAML 1.1), so it's banned |
| Money & prices | **Integer paise (`Paise = NewType(int)`)** in OMS/risk/orders; `Decimal` (ROUND_HALF_UP) only inside the fee/tax calculator; `float64` only inside indicator maths | both | **[CHANGED]** Exact tick checks (`price % tick == 0`), no float drift, works with numba, Arrow and Postgres BIGINT |
| Numerics | **polars 2.2**, numpy 2.5, numba 0.68 | both | ⚠ Polars 2.x lazy `join`/`group_by` **don't preserve row order**. Always pass `maintain_order=` or sort explicitly. |
| Serialization | **msgspec 0.22** Structs on the hot path; **orjson 3.13** for logs and canonical audit JSON (`OPT_SORT_KEYS`); pydantic at boundaries | both | |
| Time & calendar | stdlib `zoneinfo` + `tzdata`; injectable **Clock** (RealClock/SimClock); **custom Clock-driven `AsyncScheduler`** (~120 lines); NSE calendar = `config/nse_calendar_overrides.yaml` + **pandas_market_calendars 5.6.1** (NSE) + nightly reconciliation against NSE's holiday API | both | **[CHANGED]** APScheduler rejected: 4.x is still alpha, and 3.x uses the real wall clock so backtests can't drive it. exchange_calendars has no NSE calendar. |
| Clock sync | chrony → Amazon Time Sync `169.254.169.123`, `makestep 0.1 3` (step only at boot) | exec | Alert above 50 ms, halt above 100 ms |
| OLTP database | **PostgreSQL 18.7**, self-managed in Docker on the execution node; **SQLAlchemy 2.1 `[asyncio]` + asyncpg 0.32**; Alembic 1.20 | exec | **[CHANGED]** Native monthly partitions (no TimescaleDB). `VARCHAR + CHECK` instead of PG enums. pgBackRest WAL archiving to S3 for point-in-time recovery. |
| Vector store | **pgvector 0.8.7 in the research Postgres (home PC)**: `halfvec(768)`, B-tree `(symbol, published_at DESC)` + exact cosine (no HNSW for now); sparse = Postgres FTS (`simple` ‖ `english`, GIN); RRF k=60 | research | **[CHANGED by Phase 1 research]** The symbol + 36 h filter leaves 10–60 chunks, so exact search is faster than HNSW |
| Market-data lake | Hive-partitioned **ZSTD Parquet** + Polars + **DuckDB 2.0** | research | About 0.87 GiB for 5 years of 1m bars on 250 symbols |
| Cache / bus | **[CHANGED]** **Valkey 8.1.12** (BSD licence; replaces Valkey), self-hosted with AOF `everysec` and `maxmemory-policy noeviction`; client `redis[hiredis]==8.2` with `protocol=3` passed as a keyword (not a URL query) | exec | Cross-process: **Valkey Streams** (`MAXLEN ~100000`). In-process: **4-priority TypedEventBus** (P0 kill/risk/fill > P1 orders > P2 market data, drop-oldest > P3 telemetry). |
| HTTP / WS (brokers) | **httpx 0.28 + websockets** with thin native async adapters; vendor SDKs only where unavoidable, isolated behind the adapter; tenacity | exec | smartapi-python is stale (1.5.5); kiteconnect needs Twisted |
| NSE / BSE data | **[CHANGED by 0B + 1A-bis]** **Upstox API** (Analytics Token) for pre-open, FII/DII, news, fundamentals; **NSE + BSE official RSS** via an always-on collector; **NSE published files** (nsearchives) via httpx. No website-API scraping (`curl_cffi` removed, D15 = a) | research + collector | `jugaad-data` (bhavcopy/archive helpers) optional |
| PDF / OCR | **pypdfium2** (triage/render) → **pdfplumber** (text + tables) → **docling** fallback; OCR **rapidocr** + **tesseract** `eng+hin`, selective, ≤ 3 pages | research | **[CHANGED]** PyMuPDF dropped (AGPL) |
| LLM | Rules → **FinBERT** (ONNX, local) → **Groq free** → **Gemini free** → **Ollama `qwen3:4b`** (local) → NEUTRAL; optional **Claude Haiku 5.5** backend, off (₹0 rule) | research | **[CHANGED, zero budget]** Never on the execution image; no account data ever sent to free tiers |
| Embeddings | **fastembed** + `BAAI/bge-base-en-v1.5` int8 ONNX (768-dim, ≈ 0.2 GB) | research | **[CHANGED]** torch/sentence-transformers no longer needed for embeddings |
| API / bot | FastAPI 0.165 + uvicorn 0.54 (health/control plane); **aiogram ≥ 3.34** for Telegram (includes the bot-token-leak security fix) | exec | |
| Observability | **structlog 26.1** (QueueHandler, IST timestamps, secret redaction); **prometheus-client 0.26** shipped to **Grafana Cloud free**; **Healthchecks.io free** dead-man's switch; **Sentry Developer free** (overage billing off); **Telegram bot** for alerts. Local Prometheus/Alertmanager optional | both | **[CHANGED, zero budget]** Off-host alerting through free SaaS instead of a self-hosted research-node Prometheus |
| Secrets | **[CHANGED, zero budget]** **sops + age** (encrypted in git; age key on the VM, 0400, offline backup) → decrypted into tmpfs `/run/tradeassist-secrets`; alternative OCI Vault (free). Daily broker token encrypted with **AES-256-GCM** (AAD `env:broker:trading_date`) | both | AWS SSM dropped with AWS |
| Host security | **[CHANGED]** OCI security list with **no inbound** except Tailscale; SSH only over Tailscale; **Reserved Public IPv4** for the broker whitelist; unattended upgrades; non-root containers | exec | |
| Containers | One multi-stage Dockerfile with **`execution` and `research` targets** on `python:3.14-slim-bookworm`; UID 10001, read-only rootfs, `cap_drop: ALL`, `no-new-privileges` | both | CI asserts the execution image contains **no** torch / sentence_transformers / anthropic / curl_cffi / pymupdf |
| Supervision | docker compose under a **systemd unit** with `Restart=on-failure`, `StartLimitBurst=3`; compose `restart: "no"` for the engine, `stop_grace_period: 35s` | exec | Stops crash-loop order storms |
| CI/CD | GitHub Actions on **ubuntu-24.04**, actions **pinned by commit SHA** (setup-uv has no floating major tags since v8) | — | 5 gates: static+security → unit/property/golden (3.13+3.14) → integration (pgvector:pg18 + valkey services) → image build + purity check → **deploy freeze 08:00–16:00 IST and special sessions** |
| Testing | pytest 9.2, pytest-asyncio 1.5 (`asyncio_mode=auto`), hypothesis, **time-machine** (not freezegun), **respx** (httpx), **syrupy** snapshots, **testcontainers** (local) / CI services, pytest-benchmark, coverage per-package script, alembic-verify | dev | curl_cffi can't be mocked by respx, so wrap it behind an `AsyncHttpClient` protocol with a replaying `FixtureHttpClient` |
| AI-agent rules | **`AGENTS.md`** (canonical, ~150 lines) + thin **`CLAUDE.md`** that imports `@AGENTS.md`; `.claude/settings.json` deny rules for secret files and a Stop hook that runs ruff + guardrails | — | No `.cursorrules` (avoids drift between rule files) |
| Dashboard frontend | React + Vite + TS + TradingView Lightweight Charts | — | Phase 8; not covered by 0A |

**Hosting cost [CHANGED, zero budget]:** execution node on **OCI Always Free A1 (ARM64)** in Mumbai, **₹0/month**; research node on your home PC; backups on R2/B2 free tiers; monitoring on free tiers (Phase 9). ⚠️ The A1 host is ARM, so Phase 0 must confirm every execution-group dependency ships aarch64 wheels.

---

## 7. Repository layout

**[CHANGED]** This replaces the earlier flat layout with the hexagonal package from 0A. `import-linter` enforces the layers: `apps → adapters → infrastructure → application → domain → core`. Execution code may **never** import `tradeassist.research`, torch, anthropic, curl_cffi or pymupdf.

```
TradeAssist/
├── AGENTS.md                          # canonical agent rules: laws §2, verify commands, domain invariants
├── CLAUDE.md                          # thin: @AGENTS.md + pointers to runbooks
├── .claude/settings.json              # deny Read(.env*), Read(**/*secrets*); Stop hook: ruff + ast_guardrails
├── pyproject.toml · uv.lock · justfile
├── Dockerfile                         # targets: execution, research
├── compose.exec.yml · compose.research.yml · compose.dev.yml
├── .pre-commit-config.yaml
├── .github/workflows/ci-cd.yml
├── config/
│   ├── market_rules.yaml              # YAML 1.2, effective-dated, contiguous, validated (values from 0B)
│   ├── nse_calendar_overrides.yaml    # Muhurat/Budget sessions, ad-hoc closures, settlement holidays
│   ├── broker_limits.yaml
│   ├── strategy.yaml                  # screener/SMC/scoring params (walk-forward tunable)
│   └── risk.yaml                      # risk fraction, heat, DD, stop floor, friction caps
├── deploy/                            # systemd units, chrony.conf, prometheus/, alertmanager/, pgbackrest/, iam/
├── docs/
│   ├── IMPLEMENTATION_PLAN.md
│   ├── research-prompts/ · research-reports/
│   ├── verification/VERIFICATION_LOG.md
│   ├── adr/ADR-001 … ADR-014
│   ├── reference/broker-schemas.md    # scrip-master quirks per broker
│   └── runbooks/                      # halt-and-recovery, login failure, IP change, broker outage, alembic-postgres18
├── migrations/                        # alembic (env.py excludes partitions) + sql/audit_hash_chain.sql
├── scripts/                           # ast_guardrails.py, check_pkg_coverage.py, verify_audit_chain.py,
│                                      # backfill_history.py, plot_smc.py, replay_day.py
├── src/tradeassist/
│   ├── core/                          # clock.py, scheduler.py, events.py (TypedEventBus), halt.py,
│   │                                  # logging.py, metrics.py, ids.py (UUIDv7)
│   ├── config/                        # settings.py (AppSettings + secrets source), market_rules.py, calendar.py
│   ├── domain/                        # pure logic, no I/O
│   │   ├── money.py                   # Paise, round_to_tick, Decimal fee helpers
│   │   ├── instruments.py · orders.py (order FSM) · positions.py
│   │   ├── risk/                      # cost_model, position_sizer, portfolio_guard
│   │   ├── screener/                  # quant_factors, watchlist_funnel
│   │   ├── smc/                       # primitives, vwap, liquidity, state_machine
│   │   └── decision/                  # confluence, pipeline (pure parts)
│   ├── application/                   # use-cases: premarket, intraday_loop, eod_scheduler, reconciliation
│   ├── infrastructure/
│   │   ├── db/                        # models, repositories, audit writer
│   │   ├── cache/                     # valkey client, streams
│   │   ├── lake/                      # parquet writer, duckdb reader
│   │   ├── secrets/                   # ssm source, token_vault (AES-GCM)
│   │   └── instruments/               # refresh pipeline, master parsers (fyers, dhan, kite, upstox, angel, nse)
│   ├── adapters/
│   │   ├── brokers/                   # base.py (BrokerGateway Protocol), paper.py, dhan.py, upstox.py, fyers.py,
│   │   │                              # zerodha.py, angel.py, gateway.py (single chokepoint), rate_limiter.py,
│   │   │                              # mod_governor.py, order_synth.py, static_ip.py, session_manager.py
│   │   ├── marketdata/                # feed adapters, bar_builder, depth
│   │   ├── http/                      # AsyncHttpClient protocol + implementations
│   │   └── telegram/
│   ├── research/                      # NEVER imported by execution code
│   │   ├── ingestion/                 # nse_public_files (RSS/archives, httpx), history_loader
│   │   ├── rag/ · agents/             # llm_client, catalyst_scorer, news_verdict, reflection
│   │   ├── backtest/                  # sim_broker, walk_forward_engine, metrics
│   │   └── copilot/
│   └── apps/
│       ├── execution/__main__.py      # engine entrypoint
│       ├── research/__main__.py
│       ├── collector/                 # always-on NSE/BSE RSS collector (OCI; httpx + XML only)
│       ├── api/                       # FastAPI (health, control, dashboard API)
│       └── bot/                       # aiogram Telegram bot
├── web/                               # React dashboard (Phase 8)
└── tests/  unit/ · property/ · golden/__snapshots__/ · integration/ · benchmark/ · chaos/ · test_phaseN_*.py
```

**Path mapping.** Phases 1–8 below still use the earlier short paths. Read them through this table:

| Path used in phase text | Actual location |
|---|---|
| `src/config/*` | `src/tradeassist/config/*` |
| `src/core/*` | `src/tradeassist/core/*` |
| `src/instruments/*` | `src/tradeassist/domain/instruments.py` + `infrastructure/instruments/` |
| `src/ingestion/*`, `src/rag/*`, `src/agents/*`, `src/backtest/*`, `src/copilot/*` | `src/tradeassist/research/…` |
| `src/agents/schemas.py` | `src/tradeassist/domain/schemas.py` (shared contracts; no LLM imports) |
| `src/marketdata/*` | `src/tradeassist/adapters/marketdata/*` (+ `infrastructure/lake/` for storage) |
| `src/screener/*`, `src/smc/*`, `src/decision/*`, `src/risk/*` | `src/tradeassist/domain/…` |
| `src/execution/adapters/*`, `src/execution/{gateway,rate_limiter,mod_governor,order_synth,static_ip,session_manager}.py` | `src/tradeassist/adapters/brokers/*` |
| `src/execution/{order_state,position_book}.py` | `src/tradeassist/domain/{orders,positions}.py` |
| `src/execution/{eod_scheduler,trailing,broker_router}.py`, `src/post_market/*` | `src/tradeassist/application/*` |
| `src/api/*`, `src/alerts/*`, `src/main.py` | `src/tradeassist/apps/{api,bot,execution}/` |

---

## 8. Daily lifecycle timeline (IST)

> **Updated 2026-11-28 from 0B.** This is the **CAS v2 regime (from 2026-12-07)**, which will be in force when the system goes live. All times come from `market_rules.yaml` via `rules_for(today)`. Backtests on earlier dates use the rules in force then: pre-open before and after 2026-09-07, cash close at 15:15 for F&O stocks during CAS v1 (2026-08-03 → 2026-12-06), and so on. **The square-off times below are provisional.** Brokers haven't published their post-7-Dec MIS cutoffs; Phase 5.6 derives them from the chosen broker's cutoff.

| Time | Job | Owner module | Failure behaviour |
|---|---|---|---|
| 00:00 / 03:30 / 06:00 | Broker tokens expire (Angel / Upstox / Zerodha); Upstox funds service is down 00:00–05:30 | session_manager | — |
| 07:30 | Stack starts (systemd timer); secrets to tmpfs; Telegram boot banner. Calendar check against `nse_calendar_overrides.yaml` + broker holiday data | deploy, config/calendar | Drift → alert only |
| 07:45 | Health check: DB, Valkey, disk, halt latch (3 layers), clock skew (NTP < 100 ms) | core/halt | Halt and alert |
| 08:00 | Instrument-master refresh (broker + FYERS + Dhan + NSE public files) → invariant gate → diff → atomic swap (Phase 0.7) | infrastructure/instruments | Gate fails → keep yesterday's copy and alert |
| 08:00–08:30 | Pull the collector's RSS ledger (NSE + BSE) + PDF downloads; participant OI and other NSE published files; FII/DII via the Upstox API (Phase 1.1–1.2) | research/ingestion, rag | Degrade to NEUTRAL |
| 08:30 | **Daily login.** Automated TOTP where the broker officially supports it (Dhan, Angel); otherwise a Telegram approval link (Zerodha, Upstox, FYERS). Plus **static IP verification** | session_manager, static_ip | No login by 09:10 means no trading that day (alert every 5 min) |
| 08:30–09:05 | Catalyst scoring per F&O symbol → Valkey `catalyst:{YYYYMMDD}:{sym}` | research/agents | Missing symbol scored NEUTRAL |
| 08:45 | Pre-market clock gate (chrony offset ≤ 100 ms, synced) | core/halt | Halt |
| 08:55 | Instrument-master readiness gate (master must be today's) | core/halt | Halt |
| 09:00–09:10 | **Pre-open order entry** (limit+market until 09:05, then limit-only; random close 09:08–09:10) | — | — |
| 09:10–09:12 | Pre-open matching. Equilibrium (IEP) is final | — | — |
| **09:10:45–09:12:00** | Phase 1 Stage 4: pre-open merge (IEP, gap, imbalance) from the **broker API** into the scorecards (no LLM) | research/ingestion | Missing → `preopen=null`, flagged |
| **09:12:30** | **Funnel Stage A** → 25 candidates | domain/screener | Missing pre-open data → rank without gap/imbalance and flag |
| 09:13 | Subscribe WS for the 25 candidates plus indices (NIFTY 50, sectorals); start the bar builder | adapters/marketdata | Reconnect with backoff |
| 09:15 | Market open; SMC state machines start | domain/smc | — |
| 09:15–09:45 | Initial Balance window (IBH/IBL) | domain/smc | — |
| 09:20:02 | **Funnel Stage B** → **6–8** active symbols (fewer or zero is acceptable) | domain/screener | — |
| 09:20 → entry cutoff | Setup detection → decision → sizing → (approval) → execution; trailing on candle close | domain, application | Kill switch on DD or 3 consecutive losses |
| Continuous (24×7) | **Collector on OCI** polls NSE + BSE RSS every 5–10 min (60–90 s in market hours) into `rss_ledger`; new items in market hours → Tier 0 rules → event-driven news verdict | apps/collector, research/agents | Gap → `calendar_state=UNKNOWN` |
| **Entry cutoff** (provisional **14:45**) | Block new intraday entries in all cash stocks. Formula: earliest MIS cutoff of the chosen broker − 35 min | domain/risk time gate | — |
| **System square-off** (provisional **15:05–15:10**) | Square off all MIS positions, worst first, via the escalation ladder; cancel resting SL orders first. Formula: broker MIS cutoff − 15 min, finishing by cutoff − 10 min | application/eod_scheduler | Escalate to a wider limit or broker MPP, then page the user |
| 15:15 | Assert flat and no open orders | application/eod_scheduler | Page the user; manual flatten runbook |
| ~15:20–15:25 | Broker MIS auto-square-off (expected post-7-Dec values; fees ₹0–₹88.50 per order) | broker | Must never be reached |
| 15:30 | Continuous trading ends for **all** cash stocks; F&O stocks enter the closing auction 15:30–15:40 (the system never trades in the auction) | — | — |
| 15:45 | F&O close (stock and non-expiring index; expiring index stops at 15:30 on expiry day) | — | — |
| 16:05 | EOD reconciliation (orders vs fills vs positions); P&L with costs | application/reconciliation | — |
| 18:00–20:00 | Contract note import, slippage analysis, reflection agent, tax ledger update | application, research/agents | — |
| 21:00 | Backfill today's 1m bars to the lake (broker historical API); nightly backtest regression | infrastructure/lake, research/backtest | — |
| 23:59 | Session token wiped | session_manager | — |

---

## Phase 0 — Foundations **[ADDED]**

> **Updated 2026-11-28 with the Phase 0A research** (engineering foundations). Tasks 0.3 (rule values) and 0.17 (verification register) still wait for the **0B report** (regulatory verification). The 0A decisions are summarized in Appendix F, which ADR-001…014 will record.

**Goal:** the scaffolding every later phase relies on. The original research assumes it exists but never asks for it.
**Duration:** about **2 weeks** (was 1–1.5). 0A added the audit hash chain, encrypted secrets, two container images and a 5-gate CI.
**Inputs:** 0A report (received), 0B report (pending; it blocks the final values in `market_rules.yaml`).

### Tasks

0.1 **Repo, toolchain & agent rules**
- `uv init` with a src layout (`src/tradeassist`), `requires-python = ">=3.13,<3.15"`, and dependency groups `execution` / `research` / `dev` (`[tool.uv] default-groups = ["dev","execution"]`). Pin uv with `required-version`.
- `justfile` recipes: `lint`, `fmt`, `type`, `arch` (lint-imports + AST guard), `test`, `test-int`, `bench`, `build-exec`, `build-research`, `migrate`, `verify-audit`, `security-audit`.
- ruff configuration with the rule set and banned APIs listed in §6. Test files ignore S101/DTZ.
- mypy `--strict` with `pydantic.mypy` (`init_forbid_extra`, `init_typed`), `warn_unreachable`, run with `-n auto`.
- import-linter contracts:
  1. a layers contract (`apps → adapters → infrastructure → application → domain → core`);
  2. a forbidden contract stopping `apps.execution`, `domain` and `application` from importing `tradeassist.research`, `torch`, `sentence_transformers`, `anthropic`, `curl_cffi` or `pymupdf`;
  3. **[ADDED, law L1]** `domain.risk`, `domain.smc` and `domain.screener` may not import anything LLM-related;
  4. only `adapters.brokers.gateway` may import the concrete broker adapters.
- `scripts/ast_guardrails.py` (from 0A, extended): ban `datetime.now/utcnow`, `date.today` and `time.time/time_ns` outside `core/clock.py`; ban `.MARKET` and `order_type="MARKET"`. **[ADDED]** Also ban `datetime.now(UTC)`, which ruff's DTZ rules don't catch.
- `.pre-commit-config.yaml`: ruff check/format, gitleaks, AST guard, lint-imports.
- **`AGENTS.md`** (canonical, ≤ 150 lines): the §2 laws, the verify commands, and the **domain invariants with their required replacements**:
  - an injected Clock instead of wall-clock calls;
  - Paise instead of float;
  - LIMIT / SL_LIMIT instead of MARKET;
  - the CAS 15:15 cutoff read through `market_rules.for_date()`;
  - ruamel.yaml instead of PyYAML;
  - an explicit order for Polars joins;
  - sops/age-encrypted secrets instead of `.env`.
  
  A thin **`CLAUDE.md`** imports `@AGENTS.md`. `.claude/settings.json` holds the permission deny rules and a Stop hook.

0.2 **Settings** (`config/settings.py`)
- Frozen `AppSettings(BaseSettings)`: `env_prefix="TRADEASSIST_"`, `env_nested_delimiter="__"`, `extra="forbid"`, and `SecretStr` for every credential.
- Source precedence: init kwargs (tests) → environment → **sops/age-decrypted tmpfs `/run/tradeassist-secrets`** (prod; OCI Vault optional) → non-secret defaults. Missing or invalid settings **fail at startup**.
- Fields: `env ∈ {dev, paper, prod}`, `live_trading_armed`, `WHITELISTED_PRIMARY_IP` / `SECONDARY_IP`, DB/Valkey DSNs, broker credentials, `ANTHROPIC_API_KEY` (research node only), Sentry DSN, Telegram bot token and chat ID, halt sentinel path.
- **Live-order guard:** any live broker adapter refuses to construct unless `env == "prod"` **and** `live_trading_armed == "YES_LIVE_MONEY"`.

0.3 **Versioned market rules** (`config/market_rules.py` + `config/market_rules.yaml`)
- Load with `ruamel.yaml.YAML(typ="safe")` (YAML 1.2) into frozen pydantic models (`MarketRulesRegistry` → `MarketRuleVersion`). Quote all `HH:MM` strings anyway, as a second safety layer.
- Registry validation (from 0A): `effective_from` strictly ascending; **no overlaps and no gaps** (`prev.effective_to + 1 day == next.effective_from`); exactly one open-ended terminal version; ascending tick bands with an open-ended top band; session order checks.
- **[ADDED to 0A's schema]** Each version also carries:
  - **System cutoffs kept separate from broker cutoffs**: `system_entry_block_{cas,non_cas}`, `system_squareoff_{cas,non_cas,fno_mis,fno_nrml}`, and per-broker `broker_autosquareoff.<broker>.{cas,non_cas,fno}`. A validator asserts each system square-off happens **before** the earliest broker auto-square-off and the exchange cutoff. (0A merged these into one field.)
  - F&O cost schedules (futures, options) and fallback lot sizes.
  - Algo limits (`ops_threshold`, `client_ops_cap: 8`, `market_orders_allowed: false`, `static_ip_required`).
- Rule versions: **12 effective-dated versions from 2024-01-01 to the CAS v2 regime of 2026-12-07**, with values from the 0B report (see Appendix G for the list). Load the 0B YAML as the data source and convert it into this schema. Separately, `config/broker_limits.yaml` holds per-broker limits and **MIS auto-square-off cutoffs, versioned by date** (post-7-Dec cutoffs are placeholders until brokers publish them).
- `rules_for(date)` / `for_date(date)` is the only way code reads these values.
- **Square-off times are computed, not configured:** `system_squareoff_*` is derived from the chosen broker's MIS cutoff minus safety margins (Phase 5.6). Under CAS v2 (from 2026-12-07) all cash stocks trade until 15:30 again. The validator checks the derived times against both the exchange session and the broker cutoff.

0.4 **Money & ticks** (`domain/money.py`)
- `Paise = NewType("Paise", int)`.
- `round_to_tick(price, tick, side)` is **direction-aware**: a passive buy rounds down; a marketable buy limit rounds **up**, and a marketable sell rounds down, so the order stays marketable.
- `tick_for(price, rules, instrument)`: the instrument master's tick wins. The rule bands are only for validation and alerts.
- `inr(paise)` is for display only.
- Fee arithmetic in `Decimal` with `ROUND_HALF_UP` to 1 paise, converted back to `Paise` at the boundary.
- **Golden test (from 0A, arithmetic checked):** Zerodha calculator example, buy 1,000 @ ₹400 and sell 1,000 @ ₹440, gives **₹200.62** total. Breakdown: brokerage 40.00, STT 110.00, exchange 25.79, SEBI 0.84, stamp 12.00, GST 11.99. The rates are re-confirmed by 0B.

0.5 **Clock & scheduler** (`core/clock.py`, `core/scheduler.py`)
- `Clock` protocol: `timestamp_ns`, `monotonic_ns`, `now_utc`, `now_ist`, `today_ist`, `sleep`, `schedule_at`. Implementations: `RealClock` and `SimClock` (min-heap of `(wake_ns, seq, Future)`, FIFO on ties, can't move backward).
- **[FIX to 0A code]** `SimClock.advance_to` must **drain until quiescent**: keep yielding until no ready callbacks remain. A single `sleep(0)` per wake-up misses coroutines that schedule a new sleep after more than one await.
- **[FIX to 0A code]** `RealClock.now_utc` must build the datetime from integer ns (`divmod`), not `ns/1e9` float division, which loses microseconds.
- `AsyncScheduler` (~120 lines) runs named IST jobs from §8 through the injected Clock, so the **same schedule runs in backtests**. Misfire policy: a job missed by more than its grace time is logged and skipped, never run late, except safety jobs (square-off, flat check), which run immediately.
- Rule: rate limiters, timeouts and watchdogs use `monotonic_ns`; event timestamps and calendar logic use `now_utc`.

0.6 **NSE calendar** (`config/calendar.py`), three tiers
1. `config/nse_calendar_overrides.yaml` (authoritative): weekend Muhurat/Budget sessions with their timings, ad-hoc closures, and **settlement holidays** (market open but no T+1 clearing; flagged as such).
2. pandas_market_calendars 5.6.1 `NSE`, loaded once at startup into plain Python date sets, so pandas stays off the hot path.
3. **[CHANGED by 0B]** NSE's holiday API is a website endpoint, and the ToS restricts automated access. Instead, enter NSE's yearly holiday **circular** (2026: NSE/CMTR/71775 + ad-hoc NSE/CMTR/72260; **2027 not yet published**, expected mid-December 2026) into the overrides file by hand when it's released. A 07:30 job cross-checks against the broker's holiday or market-status data and **alerts on any drift** without editing trading state. A year with no official circular loaded is flagged **provisional**, and the system won't trade that year's dates until it's confirmed.
- API: `is_trading_day`, `session_for(date)` (handles special-session timings), `prev_trading_day(n)`, `is_settlement_holiday`.

0.7 **Instrument master** (`domain/instruments.py`, `infrastructure/instruments/`)
- Canonical Postgres tables:
  - `instruments_canonical`, keyed by `(isin, exchange, segment)`;
  - `instrument_broker_mappings` (token per broker);
  - `instrument_symbol_history` (effective-dated renames, e.g. ZOMATO→ETERNAL).
- Fields: series, `is_fo_underlying`, **`is_cas_eligible`**, `tick_size_paise`, `lot_size`, `price_band_pct`, upper/lower circuit in paise, sector index, trade status.
- **MIS universe = series `EQ` with active trade status only.** BE/BZ/SM/ST are excluded before signal generation, and EQ→BE flips are removed automatically.
- **Sources:**
  - primary broker master;
  - **FYERS `NSE_CM_sym_master.json`** for `isCasEligible`, circuits and trade status;
  - **Dhan detailed CSV** for ISIN;
  - NSE `fo_mktlots.csv` for the F&O list and lot sizes, the source of truth for CAS eligibility;
  - NSE `sec_list.csv` for price bands;
  - niftyindices sector constituent CSVs.
- **Fallback:** if NSE archives throttle AWS, run on FYERS + Dhan alone.
- **Daily 08:00 pipeline:**
  1. fetch everything;
  2. parse with Polars/msgspec into staging;
  3. run the **invariant gate** and abort with a CRITICAL alert if NSE EQ count < 1,800, any Nifty-50 anchor ISIN is missing, an EQ row has a null ISIN or a tick ≤ 0, or more than 5% of yesterday's universe has vanished;
  4. structured diff (added, removed, renamed, EQ↔BE flips, CAS changes, tick changes) → Telegram digest;
  5. Parquet snapshot to S3;
  6. **atomic swap in one transaction**.
- **08:55 readiness gate:** if `master.trading_date != today_ist()`, set TRADING_HALTED.
- Broker quirks go in `docs/reference/broker-schemas.md`. Angel's master is all strings with tick × 100 (`"5.000000"` = 5 paise), so parse it with `Decimal` and never float. Kite has no ISIN, so bridge through the exchange token or symbol.
- The master **parsers** are Phase 0 work because the files are public downloads. Broker **order** adapters stay in Phase 5.

0.8 **Persistence** (PostgreSQL 18.7 + Alembic)
- **Execution DB (OLTP):** `orders`, `order_events`, `fills`, `positions_intraday`, `trades`, `signals`, `decisions`, `daily_pnl`, `kill_switch_events`, `sessions`, `system_state`, instrument tables. Money columns are `BIGINT` paise and time columns `TIMESTAMPTZ`. Use `VARCHAR + CHECK` instead of PG enums.
- **Research DB (home PC):** the Phase 1 tables (`attachments`, `announcements`, `extracted_texts`, `document_chunks` with `halfvec(768)` + B-tree + generated `tsv`, `catalyst_scorecards`, `llm_call_logs`, `board_meetings`, `preopen_snapshots`; R1 §9 DDL) plus `episodic_memory`. No HNSW for now.
- **Audit log** (`migrations/sql/audit_hash_chain.sql`, from 0A):
  - `audit.event_log` range-partitioned **monthly**;
  - a `BEFORE INSERT` trigger computes a SHA-256 chain under an advisory lock plus a `chain_head` row;
  - a `BEFORE UPDATE/DELETE` trigger raises;
  - TRUNCATE/UPDATE/DELETE privileges are revoked from the runtime role `tradeassist_app`, which also has no rights on `chain_head`;
  - the payload is stored as **orjson `OPT_SORT_KEYS` text** and that exact text is hashed (never `jsonb::text`).
- **[FIX to 0A]** The migration must **create the roles first** (`tradeassist_admin` owns objects, `tradeassist_app` runs the engine) before any GRANT/REVOKE.
- **[ADDED]** Rows also carry the engine's `ts_ns` from the injected Clock, alongside the DB's `clock_timestamp()`. The backtest/sim mode never writes to the prod audit log.
- Alembic `env.py`: `include_object` excludes partition children; a hand-written migration holds triggers, grants and HNSW indexes; a monthly job creates the next partition ahead of time.
- `scripts/verify_audit_chain.py` recomputes the chain end to end (CI plus nightly).
- **Daily 16:30 export:** the previous day's audit rows go to Parquet and then to an **OCI Object Storage bucket with a locked retention rule (1,826 days, WORM)**, created on day 1 (Always Free tier; expected < 5 GB over 5 years).
- **Backups:** daily encrypted `pg_dump -Fc` (14–30 day rolling) to **Cloudflare R2 or Backblaze B2 free tier** (S3-compatible; pgBackRest to the same bucket optional for point-in-time recovery); monthly restore drill.

0.9 **Cache & event bus** (`infrastructure/cache/`, `core/events.py`)
- Valkey 8.1.12: AOF `everysec` + RDB preamble, `maxmemory 512mb`, **`noeviction`**, password from `/run/secrets`.
- Client: `redis.asyncio.Valkey(..., protocol=3)` with keyword arguments, not URL query params (redis-py bug #4463). No live ACL password swaps without draining the pool.
- **Postgres is the system of record. Valkey is never the only copy of a fill or a halt.**
- `TypedEventBus` with four bounded priority queues:
  - **P0** kill/risk/fill/reject: never dropped;
  - **P1** orders/session phase: back-pressure;
  - **P2** ticks/bars: drop oldest;
  - **P3** telemetry: drop newest.

  Dispatch is strictly preemptive. Each subscriber is isolated, and **an unhandled P0/P1 handler error sets TRADING_HALTED**.
- Cross-process: Valkey Streams (`XADD MAXLEN ~ 100000`, consumer groups) for the dashboard and bot.

0.10 **Halt latch, watchdogs & shutdown** (`core/halt.py`)
- **Tri-layer persisted `TRADING_HALTED`:** Postgres `system_state` (also audited) + Valkey key + fsync'd local sentinel file written with an atomic `os.replace`.
- Pre-trade checks read all three. **Any read error counts as halted.** Startup enters HALTED if any layer says halted.
- **A restart never clears a halt.** Resuming needs `tradeassist resume --ack "<reason>" --reconciled` after a full broker position and order-book reconciliation.
- Watchdogs:
  - event-loop lag: warn above 250 ms, halt above 1 s;
  - tick silence during continuous trading: reconnect after 15 s, block new entries after 60 s;
  - 429/error bursts;
  - chrony skew above 100 ms;
  - an external systemd timer probing `/healthz` every 15 s.
- **SIGTERM sequence (≤ 30 s, inside `stop_grace_period: 35s`):** block entries → cancel working *entry* orders at ≤ 8 OPS, **leaving broker-side stop-losses in place** → wait up to 10 s for fill callbacks → flush the audit log → close WS, DB and Valkey → stop the log listener → exit 0.
- Inside the 15:15–15:20 CAS transition, `ORDER_ALREADY_CANCELLED` / `INVALID_ORDER_STATE` responses are treated as success, so the system doesn't retry into rate limits.

0.11 **Observability** (`core/logging.py`, `core/metrics.py`)
- structlog: `merge_contextvars`, IST ISO timestamp + `ts_ns` from the Clock, a **redaction processor** (keys like token/secret/password/api_key/totp/pin/authorization/cookie; values like `sk-ant-…`, `Bearer …`, JWT `eyJ…`, `?token=`), orjson renderer, bounded `QueueHandler` (10k) + `QueueListener`.
- Correlation: a UUIDv7 `correlation_id` from tick to signal to order to fill.
- Metrics (prometheus-client):
  - histograms `tick_to_signal_seconds` and `broker_order_rtt_seconds` (bucket choices from 0A);
  - gauges `halted`, `ws_last_tick_age_seconds`, `event_loop_lag_seconds`, `daily_pnl_paise`, `orders_per_second_current`, queue depths, dropped-tick counter;
  - node_exporter for `node_timex_offset_seconds`.
- **[CHANGED, zero budget]** Metrics ship to **Grafana Cloud free**, with **Healthchecks.io free** as the off-host dead-man's switch (alerting still works if the execution node dies). Optional local Alertmanager: Telegram receiver with `parse_mode: HTML`, `group_interval: 1m`, `repeat_interval: 30m`; TRADING_HALTED is never throttled.
- **Grafana Cloud free** heartbeat for a dead-man's switch (pages within 60 s if both nodes are dark).
- Sentry Cloud free: `send_default_pii=False` and a scrubbing `before_send`. GlitchTip is a one-line DSN swap.

0.12 **Secrets & host security** (`infrastructure/secrets/`)
- **[CHANGED, zero budget]** Secrets are **sops + age** encrypted files per environment (`secrets/{dev,paper,prod}.enc.yaml`) with separate age keys, so a dev key can't decrypt prod. OCI Vault (free) is an alternative.
- Postgres/Valkey get their passwords through a systemd pre-start script that writes a **tmpfs** `/run/tradeassist-secrets` (0700/0400), bind-mounted read-only.
- `TokenVault`: AES-256-GCM, a 256-bit key from the sops-encrypted secrets, a random 96-bit nonce, and **AAD = `env:broker:trading_date_ist`**, so a paper token or yesterday's token can't decrypt in today's prod session. Tokens are wiped at 23:59.
- Local dev uses `secrets.dev.enc.yaml` with sops + age, decrypted into the process environment only. If decryption fails at boot, **fail closed**; never write plaintext secrets to disk.
- `just security-audit` checks: OCI security list has no public inbound except Tailscale, no `0.0.0.0/0` inbound rules, no `.env` files on the host, containers running as UID 10001, clean gitleaks/trufflehog history.

0.13 **Containers & CI/CD**
- Dockerfile from 0A with `execution` and `research` targets (uv cache mounts, `UV_COMPILE_BYTECODE=1`, `UV_LINK_MODE=copy`, `UV_FROZEN=1`, non-root 10001, `TZ=Asia/Kolkata`).
- `compose.exec.yml`: postgres 18.7, valkey 8.1.12, engine (`restart: "no"`, read-only, `cap_drop: ALL`, healthcheck on `/healthz`).
- `compose.research.yml`: pgvector pg18, prometheus, alertmanager, research app.
- `deploy/systemd/tradeassist-exec.service`: `Restart=on-failure`, `StartLimitBurst=3`, `StartLimitIntervalSec=300`, `ExecStopPost` Telegram alert.
- GitHub Actions on `ubuntu-24.04`, all actions pinned by SHA. Five gates:
  1. **Static & security:** ruff, format, mypy, lint-imports, AST guard, secret scan.
  2. **Unit, property & golden tests** on Python 3.13 and 3.14.
  3. **Integration:** pgvector:pg18 + valkey service containers, `alembic upgrade head` from empty, audit immutability assertions, SimClock paper replay.
  4. **Execution image build + purity check:** banned packages absent.
  5. **Deploy freeze:** Mon–Fri 08:00–16:00 IST, plus any date in `nse_calendar_overrides.yaml`. The only override is `workflow_dispatch` with `HALT_CONFIRMED`.
- **[FIX to 0A]** The deploy-freeze check runs `scripts/is_market_window.py`, which loads the real `NseCalendar` (including special sessions), instead of 0A's `grep "$TODAY"`. The grep matches any line containing the date, including closures, so it would wrongly block deploys on holidays.

0.14 **Test infrastructure**
- `pyproject` pytest config: `asyncio_mode="auto"`, function-scoped loops, `--strict-markers --strict-config --benchmark-disable`, `filterwarnings=["error"]`, markers `integration` and `benchmark`.
- Hypothesis `@st.composite` OHLCV strategy: `low ≤ min(o,c) ≤ max(o,c) ≤ high`, tick-aligned, monotonic IST timestamps, circuit-freeze bars (O=H=L=C), gap opens.
- HTTP: `AsyncHttpClient` protocol + `FixtureHttpClient` (replays recorded NSE RSS/CSV and broker payloads); respx for httpx.
- DB fixture uses `TEST_DATABASE_URL` when set (CI services), otherwise testcontainers `pgvector/pgvector:pg18`.
- syrupy snapshots for broker-master normalization (including Angel ×100) and fee breakdowns. pytest-benchmark runs as a separate non-xdist job.
- `scripts/check_pkg_coverage.py`: **≥ 95% branch** coverage on `domain.risk`, `domain.orders`, `domain.money`, `core.clock`; **≥ 85%** on `adapters`, `infrastructure.db` (audit), `infrastructure.instruments`; **≥ 80%** overall. This replaces the thresholds in §20.
- Chaos tests:
  1. stopping Valkey makes the pre-trade gate reject orders;
  2. SIGTERM to a paper engine with working orders cancels them, flushes and exits 0 within 5 s;
  3. a sentinel file present at boot means HALTED.

0.15 **Broker gateway contract** (`adapters/brokers/base.py`) **[moved earlier from Phase 5, per 0A]**
- `BrokerGateway` protocol: `place_limit_order`, `place_sl_limit_order`, `modify_order`, `cancel_order`, `get_orderbook`, `get_positions`, `get_funds`, `margin_for`, `subscribe_order_updates`, `download_instrument_master`, `trigger_kill_switch` (optional), plus `capabilities`.
- No market-order method exists, by construction.
- Phase 0 also delivers a **minimal in-memory `PaperBrokerGateway`**: immediate fills at the limit price, used by tests and the SimClock replay. The realistic L2 fill model stays in Phase 7.

0.16 **ADRs:** write `docs/adr/ADR-001…014` from Appendix F, including the alternatives rejected and the confidence level for each.

0.17 **Verification register:** fill in from the **0B report** (pending). Update `market_rules.yaml` versions, `broker_limits.yaml` and `VERIFICATION_LOG.md`.

**Phase 0 gate** (all must pass in CI):
- ruff, format, `mypy --strict`, lint-imports and AST guard all exit 0; secret scan clean.
- `market_rules` validators reject overlap, gap, a non-terminal open end, and an unquoted-time edge case. `for_date(2025-06-02)` returns pre-CAS cutoffs and `for_date(2026-08-03)` returns CAS cutoffs.
- The ₹200.62 fee golden test passes (values re-checked after 0B). Hypothesis: `round_to_tick` is always tick-aligned and direction-correct across all bands.
- SimClock: deterministic FIFO, leak-free cancellation, a full post-CAS session plus the Muhurat override date (2026-11-08) replayed through `AsyncScheduler`.
- `alembic upgrade head` works from empty. The app role gets an error on UPDATE/DELETE/TRUNCATE of `audit.event_log`. `verify_audit_chain.py` passes 100% and detects one tampered row.
- The instrument pipeline passes golden snapshots for every broker parser, and the invariant gate trips on crafted bad inputs.
- Event bus: 100 ticks then 1 kill event, and the kill event dispatches first. Subscriber failure isolation works.
- The redaction test renders all secret patterns as `[REDACTED]`.
- Chaos tests 1–3 pass. The execution image purity check passes. All execution-group dependencies install on **aarch64** (OCI A1 host).

---

## Phase 1 — Pre-market ingestion, Akamai-resilient NSE client & hybrid RAG catalyst engine

> **Heading kept for link stability. Rewritten 2026-11-28 from the compiled Phase 1 research** ([`docs/research-reports/phase-1/phase-1-compiled.md`](research-reports/phase-1/phase-1-compiled.md), cited below as "R1 §n"). Chunks 1A/1B were run **before** the compliance update, so R1 recommends scraping `www.nseindia.com/api/*` through TLS impersonation and a residential IP. **That is not built.** Follow-up chunk **1A-bis** found compliant ₹0 sources for every website-only dataset (§1.1), which settles **D15 = (a)**. Everything else in R1 is adopted, with the changes noted.

**Window:** T-1 20:30 pre-cache, then 08:00–09:12 IST, plus an intraday filings loop. **Duration:** about 2.5 weeks. **Runs on:** the research node (home PC, D13), which pushes results to the execution node (OCI) over Tailscale.

### 1.1 Data sources: all compliant (D15 settled by 1A-bis)

> **Updated 2026-11-28 with research chunk 1A-bis** ([`docs/research-reports/phase-1/1A-bis.md`](research-reports/phase-1/1A-bis.md)). Every dataset Phase 1 needs now has a compliant ₹0 source, or an explicit degraded behaviour. **No website-API (Tier 3) client is built**, and `curl_cffi` is removed from the plan. `api.bseindia.com` is **also prohibited** by BSE's website policy; only BSE's official RSS feeds are used.

| Dataset | Source | Endpoint | Notes / if missing |
|---|---|---|---|
| Corporate announcements + PDFs | **NSE RSS** + **BSE RSS** (official; BSE's RSS page explicitly allows automated feed readers) | `nsearchives…/RSS/Online_announcements.xml`; `bseindia.com/data/xml/announcements.xml`; PDFs at `nsearchives…/corporate/*.pdf` | RSS buffers last **hours, not days**, so the always-on **collector** (§1.2) is mandatory. Gap catch-up: Upstox `GET /v2/news` (7 days of headlines) only **flags** symbols affected by the gap |
| **Results / board-meeting calendar** (veto 2) | **NSE `Board_Meetings.xml`** + **BSE `BoardMeetingsFeed.xml`** + Reg 29 intimations in the announcements feed → our own `board_meetings` table | `nsearchives…/RSS/Board_Meetings.xml`; `beta.bseindia.com/Data/XML/BoardMeetingsFeed.xml` | Reg 29 requires ≥ 2 working days' notice. Handle **postponements** (a later intimation overwrites), and don't mistake quarter-end dates for meeting dates. Collector gap → `calendar_state=UNKNOWN` (§1.5) |
| Corporate actions (ex-dates) | NSE `Corporate_action.xml` + BSE `CorpActionFeed.aspx`; Upstox corporate-actions API (dividend/bonus/split/rights) | RSS + `GET /v2/fundamentals/{isin}/corporate-actions` | Missing → `data_freshness_ok=false` for that check |
| **FII/DII cash flows** | **Upstox FII/DII API** (₹0, standard plan) | `GET /v2/market/fii?data_type=NSE_EQ\|CASH&interval=1D`, `GET /v2/market/dii?…` | `buy_amount`/`sell_amount` in INR (÷ 10⁷ → ₹ crore). **History only from 2026-04-01**, so older backtests run the regime OI-only. NSDL FPI portal **not automated** (terms unclear) |
| F&O ban list, participant OI, FII derivative stats, price bands, bulk/block, ASM | NSE published files (`nsearchives`) | `fo_secban_*.csv`, `fao_participant_oi_*.csv`, `fii_stats_*.xls`, `sec_list.csv`, `bulk.csv`/`block.csv`, ASM list | Ban list missing → **halt** (core risk feed) |
| **Pre-open IEP / quantities** | **Upstox V3**: REST Full Quotes V3 (500 instruments/call) + WebSocket V3 | `GET /v3/market-quote/quotes`; WS fields `iep`, `ieq`, `iiqTotal`, `rp`, `preOpenSessionStatus` | Use `PRE_OPEN_END` from the WS to detect that matching is done; REST poll at 09:12:30 if WS drops. `total_sell_quantity` key during pre-open is **UNVERIFIED** (live test) |
| Financial results data | PDF extraction (§1.3); Upstox Fundamentals API for structured post-release numbers | `Financial_Results.xml` RSS; `nsearchives…/corporate/xbrl/` files have opaque names | **No automated XBRL parsing.** A results filing or results-day match is treated as an **event-volatility veto/flag**, not something to parse |
| Insider trading (PIT) | not used | — | — |
| Holidays | NSE circular → `nse_calendar_overrides.yaml` (Phase 0.6) | — | — |

- **Upstox is the data broker (D2).** Use its **read-only Analytics Token (1-year validity)** for market data, FII/DII, news and fundamentals, so the research node needs **no daily login**. ⚠️ Which endpoints the Analytics Token covers is only confirmed for FII/DII; check quotes V3, the WS feed and news during setup.
- **HTTP stack** (R1 §5): `httpx` + `hishel` cache → `purgatory` circuit breaker per origin → `aiolimiter` (≤ 1 req/s per NSE/BSE host; Upstox within its published limits) → `tenacity` exponential backoff with jitter (retry only 429/5xx/timeouts). Check whether `purgatory` accepts an injectable Clock; otherwise write a ~60-line Clock-native breaker.
- Golden fixtures for every parser; a 22:00 IST canary that alerts on feed schema drift (strict required fields, `extra="allow"` + a drift counter).

### 1.2 Collector, pipeline schedule & stages

**[ADDED by 1A-bis] Always-on RSS collector (on the OCI execution node).** A small separate container (`apps/collector`: httpx + XML parsing; no ML or broker dependencies):
- polls **NSE** `Online_announcements.xml`, `Board_Meetings.xml`, `Corporate_action.xml`, `Financial_Results.xml` and **BSE** `announcements.xml`, `BoardMeetingsFeed.xml`, `CorpActionFeed.aspx`;
- **every 5–10 min, 24×7**, and **every 60–90 s during 09:00–15:30**;
- writes deduplicated items (SHA-256 of source + id + title) into an `rss_ledger` table in execution Postgres;
- records every poll in `collector_polls`, so gaps are measurable;
- downloads nothing heavy (PDFs are fetched later by the research node);
- emits a Healthchecks.io ping each cycle.

| Stage | Window (IST) | Work | Deadline behaviour |
|---|---|---|---|
| 0. Evening pre-cache | T-1 20:30 | Participant OI, FII stats, ban list, bulk/block, ASM/price bands (nsearchives); **Upstox FII/DII cash**; into research Postgres keyed by `trade_date` | Re-tried at 08:00 |
| 1. Ingest & triage | 08:00–08:15 | Pull the collector's `rss_ledger` since the last run (over Tailscale); update `board_meetings` and corporate actions; today's ban list; **gap check** on `collector_polls` (→ Upstox news flags for gap windows); **Tier 0 regex triage before any PDF download** | Core risk feed missing → `data_freshness_ok=false` / halt |
| 2. Extract & index | 08:15–08:40 | PDF → text/tables → selective OCR → chunk → embed → upsert (§1.3) | A failed file is scored from subject-line rules only |
| 3. Score | 08:35–**09:05 hard** | FII regime + Tier 0 rules for all ~200 F&O stocks; Tier 1 classifier; Tier 2 LLM for ambiguous stocks (§1.4); one more ledger pull at 08:55; flush to Postgres + **execution-node Valkey** + atomic JSON snapshot | At 09:05 cancel the rest → `DEGRADED_NEUTRAL` (Tier 0 vetoes kept). More than 25% degraded or a core feed missing → `overall_health=HALT` |
| 4. Pre-open merge | **09:10:45–09:12:00** (WS `PRE_OPEN_END`, REST retry 09:11:30) | Upstox V3 IEP/IEQ/imbalance → `preopen_gap_pct`, `imbalance_ratio`; vetoes for \|gap\| > 6% or IEQ = 0; log the daily snapshot; update Valkey + snapshot. **No LLM** | Unavailable → `missing_inputs+=["preopen"]` |
| 5. Intraday filings loop | 09:15–15:30 | Runs **on OCI**: the collector's 60–90 s polls feed new items → Tier 0 rules immediately (vetoes) → if escalated, queue for LLM re-score (research PC if online; otherwise Tier 0 result only) → news verdict to Valkey | Quota hit → local Ollama → `DEGRADED_NEUTRAL` |

- Concurrency (R1 §5): stdlib `asyncio.TaskGroup` + Clock-driven deadlines + `safe_call` result wrappers; `Semaphore(4–6)` for downloads; `ProcessPoolExecutor(2–4, max_tasks_per_child=50)` for extraction; one embedding worker (`OMP_NUM_THREADS=2–4`); `Semaphore(3–5)` for LLM calls, paced to provider token limits.

### 1.3 Document processing & retrieval (R1 §7, adopted)

- **Extraction (permissive licences only):** `pypdfium2` (triage, 300 DPI render) → `pdfplumber` (text + tables) → `docling` fallback in a memory-bounded subprocess for broken layouts; skip files over 15 MB unless high priority. **PyMuPDF dropped** (AGPL). XBRL parsing (`lxml`) is used only if XBRL becomes available through a compliant source.
- **OCR (selective):** `rapidocr` (ONNX, CPU) primary; `tesseract` `eng+hin` for Hindi. Triggered per page when there are < 50 non-whitespace chars, more than 20% garbage/CID chars, or more than 70% image area with < 100 chars. **Capped at the first 3 pages**, and only for filings Tier 0 flags as regulatory, resignation, order-win or litigation.
- **Chunking:** filings ≤ 600 tokens are kept whole; otherwise heading-aware chunks of 350–450 tokens with 50-token overlap. Tables stay intact (Markdown, header repeated when split). Each chunk is prefixed with `[SYMBOL | CATEGORY | DATE | SECTION]`.
- **Embeddings [CHANGED]:** **`BAAI/bge-base-en-v1.5` int8 ONNX via `fastembed`** (768-dim, about 0.2 GB), replacing bge-large (1024-dim, 1.2 GB, about 3× slower on CPU for about 1 MTEB point). `bge-small` (384-dim) if the PC has 8 GB RAM.
- **Sparse [CHANGED]:** **Postgres full-text search** (`to_tsvector('simple') || to_tsvector('english')`, GIN, `ts_rank_cd`), replacing `rank_bm25`. ParadeDB is excluded (AGPL).
- **Fusion:** RRF k=60 over top-20 dense + top-20 sparse → top-8. Reranker (`ms-marco-MiniLM-L-6-v2` ONNX) only when there are more than 25 filtered candidates.
- **pgvector [CHANGED]:** `halfvec(768)` with a **B-tree on `(symbol, published_at DESC)` and exact distance**. The symbol + 36 h filter leaves 10–60 chunks, so **no HNSW** until cross-stock historical search exists.
- Config file: `config/retrieval.toml` (R1 §7 block, verbatim).

### 1.4 Catalyst scoring: three tiers (R1 §8; D7 changed for the zero budget)

1. **Tier 0, deterministic rules** (≈ 50–60% of filings): ordered regex on subject + attachment text + extracted text, using the category → action table and the **hard-veto list** in R1 §6. Vetoes always win: `final_veto = tier0_veto or llm.event_risk_veto`.
2. **Tier 1, local classifier** (≈ 15–20%): `ProsusAI/finbert` (ONNX int8) on the headline + first 400 tokens. It auto-resolves only at confidence ≥ 0.85 and **only after** that threshold is calibrated on 100+ labelled NSE filings. Disabled until then.
3. **Tier 2, LLM** (≈ 20–30%, about 5–25 stocks/day). Behind a `ScoringBackend` protocol:
   - **Groq free tier** (primary; model ID in config, e.g. `openai/gpt-oss-120b`);
   - → **Gemini API free tier** (secondary; prompts may be used for training, which is acceptable because filings are public, but never send account data);
   - → **Ollama `qwen3:4b`** locally (offline fallback, 90 s timeout);
   - → `DEGRADED_NEUTRAL`.

   **Optional paid backend:** Claude Haiku 5.5 (≈ ₹14/month after Tiers 0–1) behind the same protocol, **off** under the zero-budget rule. Model IDs from R1 (`qwen3.8-27b`, `gemini-3.5-flash-lite`) are UNVERIFIED and checked at build time.
- **Prompt and output contract:** R1 §8 system prompt and a flat five-field JSON schema, passed through each provider's native structured-output parameter (not pasted into the prompt). Filings are wrapped in `<filing id="…">` tags.
- **Guardrails:** Pydantic validation; cited IDs must be a subset of the input IDs and non-empty unless NEUTRAL; `TOXIC_NO_TRADE` forces the veto; reject rationales containing ₹/% numbers that don't appear in the input; **at most 1 retry**, then NEUTRAL. Quota guard at 80% of each free tier's daily limit; `DAILY_USD_CAP = 0`.
- **Scorecard schema [EXTENDED]:** the Phase 1 schema gains `veto_reasons`, `filing_category`, `preopen_gap_pct`, `preopen_imbalance_ratio`, `data_freshness_ok`, `status` (`OK` / `DEGRADED_RULE_ONLY` / `DEGRADED_NEUTRAL`), `completeness`, `missing_inputs`, `score_source` (R1 §9 DDL). `fii_participant_regime` stays deterministic.

### 1.5 FII participant regime (R1 §6 formula, adapted)

- R1's 4-factor score: FII index-futures long % (±2), 5-day net change (±2), 3-day FII cash (±1), FII-vs-client spread (±1). It's halved on monthly expiry/rollover days; RISK_ON ≥ 3, RISK_OFF ≤ −3.
- **Cash factor source:** the **Upstox FII/DII API** (1A-bis). Its history starts **2026-04-01**, so backtests before that date use **OI-only mode** (drop factor 3, same ±3 thresholds, max score 5), and the scorecard reports `mode`.
- **[ADDED by 1A-bis] Calendar uncertainty:** if `collector_polls` shows a gap covering any part of the last 3 trading days, set `calendar_state=UNKNOWN` for all symbols. Effect by default: no bullish catalyst bias and **half position size**; configurable to a full veto. Symbols that Upstox news flags for the gap window get a full veto that day.
- **Thresholds are UNVERIFIED.** Back-test them on 2–3 years of participant-OI files + Nifty bhavcopy before locking (Phase 6 tooling). Until then the regime contributes **at most half** of its 20-point share in the confluence score.

### 1.6 Storage & hand-off (R1 §9, adopted)

- **Research Postgres (home PC):** `attachments` (SHA-256 content-addressed, PDFs on local disk `data/pdfs/ab/<sha>.pdf`), `announcements`, `extracted_texts`, `document_chunks` (`halfvec(768)`, generated `tsv`), `catalyst_scorecards`, `llm_call_logs`, plus **[ADDED]** `board_meetings` (derived results calendar) and `preopen_snapshots`. Retention: embeddings 180 days, texts 2 years, scorecards and LLM logs forever.
- **Hand-off to execution:** push `catalyst:{YYYYMMDD}:{symbol}` (TTL 36 h) and `catalyst:{YYYYMMDD}:_meta` (`overall_health` GREEN/PARTIAL/HALT) to **Valkey on the OCI node over Tailscale**, plus a copy into execution Postgres. The execution engine treats a missing or stale `_meta` or `HALT` as **TRADING_HALTED** and reads the atomic JSON snapshot if Valkey is down.

### 1.7 Tests & Phase 1 gate

- Golden fixtures (RSS, CSV, 10–15 PDFs including scanned/encrypted/Hindi); Hypothesis fuzzing of parsers; `respx` for httpx; JSONL cassette replay for LLM backends (no paid calls in CI); real Postgres + Valkey integration tests.
- **Compliance test:** the test HTTP transport asserts **zero** requests to `www.nseindia.com/api/*` or `api.bseindia.com/*` from any component (an allow-list of hosts: `nsearchives.nseindia.com`, `www.bseindia.com/data/xml`, `beta.bseindia.com/Data/XML`, `api.upstox.com`, LLM providers).
- **Collector tests:** dedup across NSE/BSE duplicates; postponed-meeting overwrite; quarter-end-date false positives; gap detection → `calendar_state=UNKNOWN`.
- **SimClock morning replays** (R1 §10): (1) green run finishes by 09:05 + pre-open merge by 09:12; (2) a hung PDF host hits the 09:05 deadline and leaves `DEGRADED_NEUTRAL` symbols with vetoes intact; (3) total LLM failure leaves rule-only scorecards; (4) Valkey down → snapshot fallback.
- **Evaluation sets** (R1 §8): retrieval gold set (100 queries, Recall@5 primary) and classification gold set (250–300 audited filings; **`TOXIC_NO_TRADE` recall ≥ 95%** is the gate). Tier 1 and each LLM backend must be benchmarked on it before being enabled.
- **Gate:**
  - a dry run on a real morning finishes Stages 1–4 on time with ₹0 spend;
  - all scorecards land in OCI Valkey;
  - veto recall ≥ 95% on the gold set;
  - the compliance test passes.

### 1.8 Open items before building Phase 1

1. **Live checks (setup day):**
   - which Upstox endpoints the **Analytics Token** covers (quotes V3, WS V3, news, fundamentals);
   - pre-open field names during 09:00–09:15 (`total_sell_quantity`?);
   - the exact XML fields in `Board_Meetings.xml` and BSE's feed for meeting date and purpose;
   - the RSS buffer sizes;
   - exact `nsearchives` paths for the ASM and price-band files.
2. **Validate the derived results calendar** against one month of real board meetings before it's the only source of veto 2.
3. Wheel checks on Python 3.14: `rapidocr`, `ranx` (fallback `ir-measures`), `fastembed`, `onnxruntime`.

## Phase 2 — Multi-factor quantitative screener & watchlist funnel

> **Rewritten 2026-11-28 from the compiled Phase 2 research** ([`docs/research-reports/phase-2/phase-2-compiled.md`](research-reports/phase-2/phase-2-compiled.md), cited as "R2 §n"). Most of R2 is adopted. **Corrections C1–C8** are marked where this plan departs from it; Appendix I explains each.

**Window:** nightly precompute (research node) → **Stage A 09:12:30**, **Stage B 09:20:02** (execution node). **Duration:** about 2 weeks. 100% deterministic Polars/numba; no LLM.

### 2.1 Data plan (R2 §3, adopted)

- **Sources (₹0):**
  - **Upstox History V3** via the Analytics Token: 1-minute bars from 2022-01, daily from 2000; split/bonus adjusted, **not dividend adjusted**; 500 req/min.
  - Backups: FYERS Standard (1-minute from 2017), then Angel One.
  - Daily cross-check: **NSE UDiFF bhavcopy** (`nsearchives`).
  - Index files: niftyindices.

  **[ADDED]** Also pull NIFTY 50, the ~9 sectoral indices and **India VIX** history from Upstox (instrument keys to confirm from the instruments file; UNVERIFIED).
- **Backfill:** 3 years of 1-minute data for ~200 symbols ≈ 7,200 requests, about 2–3 h at Upstox limits. 5-minute bars are derived locally.
- **Corporate actions:** local **back-adjustment**. Splits/bonus: prices × r, volume × 1/r. Rights use the published ratio (flag if computed). Large special dividends are subtracted. Keep **raw and adjusted** columns plus `source`, `is_adjusted` and `available_at`. Sources: Upstox corporate-actions API + NSE/BSE corporate-action RSS, archived daily by the collector (Phase 1.2).
- **Point-in-time universe:** `universe_history(isin, symbol, start, end, reason)` seeded from `aditya-jha/nse-historical-membership` (derived from NSE circulars), cross-checked against circulars for the last 12 months, **joined on ISIN**. Stock-days that can't be reconstructed are excluded rather than filled with today's list.
- **Bars:** broker 1-minute candles are authoritative for history. WebSocket-built bars are used live and **reconciled nightly** (duplicates resolved in favour of `upstox_api`).
- **Pre-open history:** none exists for free, so **record it daily from Upstox V3 starting now** (Phase 1 Stage 4 snapshot). **[C7]** Snapshot at WebSocket `PRE_OPEN_END` (≈ 09:10–09:12 under the post-Sep-2026 rules), plus a 09:05 snapshot (end of the market-order phase) for research. R2's 09:07:30–09:08 timing is from the old timetable. Bootstrap: opening-minute volume serves as a proxy, flagged `rvol_source='proxy_open_vol'`, for about 60 sessions.
- **Lake:** Hive Parquet `exchange=NSE/segment=EQ/bar=1m/year=YYYY/month=MM/YYYY-MM-DD.parquet`, sorted `(symbol, ts)`, ZSTD, row groups of about 65k, integer paise, `ts` = bar start (IST). Idempotent nightly merge via DuckDB `INSERT OR REPLACE` on `(symbol, ts)` + `manifest.json`.
- **Nightly job (16:00–18:00):** fetch → **data-quality checks** (R2 §3.7):
  - < 370 of 375 bars;
  - zero-volume bars marked `no_trade`;
  - circuit-locked runs;
  - > 20% spike without a corporate action;
  - OHLC integrity;
  - close vs bhavcopy > 0.5%;
  - volume vs bhavcopy > 5%.

  Then stage → merge → precompute the screener state (§2.4).

### 2.2 Factor specification (R2 §4, adopted with corrections)

| Factor | Formula | Threshold | Role |
|---|---|---|---|
| Gap | `(preopen_eq_price − prev_close)/prev_close × 100` (latest snapshot with `available_at ≤ 09:12:30`) | **0.75 ≤ \|gap\| ≤ 2.50**; **\|gap\| ≥ 3.0 excluded**. The 2.50–3.0 band isn't defined in R2, so treat it as excluded | Filter |
| Sector gap agreement | `sign(gap) = sign(sector_gap)` ∧ `\|sector_gap\| ≥ 0.5\|gap\|` | required | Filter |
| ATR(14)% | Wilder, exact SMA seed + recursion (numba) | ≥ 1.80 | Filter |
| Liquidity | 20-day median traded value; 5-level depth slippage for planned size | ≥ ₹50 cr; ≤ 0.15% | Filter |
| Price | prev close | ≥ ₹100 | Filter |
| Exclusions | F&O ban; ASM/GSM stage ≥ 2; **[C4]** within 2% of the **current** circuit/operating-band edge from the broker quote (F&O stocks have dynamic bands, 0B V28); **[C3]** results/fund-raise day = **hard exclusion** (Phase 1 veto 2 is stricter than R2's "unless neutral + sector-driven") | — | Filter |
| Compression **[C5]** | `NR7 ∧ (range(T−1) ≤ 0.70×ATR20 ∨ BB-bandwidth percentile(100d) ≤ 0.25)` | — | **Rank factor (weight 0.15), not a hard filter**, until validation says otherwise |
| POIR **[C6]** | `(B_eq − S_eq)/(B_eq + S_eq)` if Upstox exposes buy/sell at equilibrium; otherwise the signed `indicative_imbalance_quantity_total / (ieq + \|iiq\|)` if the side is available; else NaN | \|POIR\| ≥ 0.30 in the gap direction adds score; opposite sign → exclude | Rank (≤ 0.15) + contrary-sign veto |
| Sector RS (Stage A) | `gap − sector_gap` (signed toward trade direction) | — | Rank |
| 5-day RS | winsorised z-score of 5-day beta-adjusted (60-day beta) excess return **vs NIFTY** | — | Rank ≤ 0.10 |
| Sector breadth | % of sector constituents above their 20-day VWAP | — | Rank 0.10 |
| Prior close location | `CLV_prev = (C−L)/(H−L)`; short side uses `1 − CLV_prev` | — | Rank ≤ 0.05 |
| CPR width percentile | standard CPR (`BC=(H+L)/2`, `TC=2P−BC`); score = `1 − pct(20d)` | — | Rank 0.05 (**no longer a gate**) |
| RVOL_0920 | `cumvol(09:15–09:20) ÷ median(same window, last 20 valid days)`, excluding expiry and event days; ≥ 15 valid days; ×0.90 if the first minute is > 50% of cumvol (alert at > 40%) | ≥ 1.80 | Stage B filter |
| First-candle range fit | `range(09:15–09:20) / ATR14` | 0.25–0.50 | Stage B filter |
| First-candle direction **[C1]** | `CLV_5m = (close − low)/(high − low)` of the 09:15–09:20 candle; side of session VWAP | long: CLV_5m ≥ 0.70 ∧ close > VWAP; short: ≤ 0.30 ∧ close < VWAP | Stage B filter |
| ORRS | 5-minute stock return − 5-minute sector index return | long ≥ 0, short ≤ 0 | Stage B filter + rank 0.20 |
| Index regime **[C2]** | NIFTY vs its **20-day SMA of close** (an index has no volume, so "20-day VWAP" is undefined); India VIX | VIX > 20: suppress longs if NIFTY < SMA20, shorts if NIFTY > SMA20 | Stage B filter |

**Excluded from deterministic decisions** (weak evidence, R2): stock-futures OI change, delivery %.

### 2.3 `WatchlistFunnel` — Stage A & Stage B

```text
STAGE A @ 09:12:30 (inputs: nightly state + pre-open snapshot only)
  universe = PIT F&O list (by ISIN) minus exclusions (2.2) minus viability failures
  keep if 0.75 ≤ |gap| ≤ 2.50 and sector agreement and not POIR-contrary
  score_A = composite(gap strength .25, POIR .15, compression .15, sector RS .15,
                      5-day RS .10, sector breadth .10, CPR narrowness .05, CLV_prev .05)
  top 25 by (−score_A, symbol)   — fewer is fine; never relax thresholds

STAGE B @ 09:20:02 (adds the first 5-min candle + RVOL_0920)
  keep if RVOL_0920 ≥ 1.80 and 0.25 ≤ range/ATR14 ≤ 0.50
       and direction rule (C1) agrees with gap side, catalyst bias and ORRS
       and index-regime rule (C2) allows the side
  score_B = composite(RVOL .30, ORRS .20, range fit .15, catalyst alignment .15,
                      VWAP distance .10, score_A .10)
  top 6–8 by (−score_B, symbol)   — fewer (or zero) is acceptable
```

- **[C1] Opening-range breakout moves downstream.** R2's "close at 09:20 beyond the 09:15–09:19 high/low" is still impossible, because the 09:20 close *is* the close of the 09:19 bar, which can't exceed that bar's own high. Stage B therefore checks **first-candle direction quality**. The breakout of the 09:15–09:20 range (a later 1-minute close beyond it) becomes an **entry condition for Phase 3/4** (`orb_break` event).
- **Composite (R2 §5):** cross-sectional `rank(pct=True)` per factor (direction-aware); NaN factors drop out and the remaining weights are renormalised; `composite = 100 × Σw·s / Σw_available`; ties broken by symbol. Log per-factor contributions to `signals` (for dashboard explainability).
- Persist both stages with per-symbol pass/fail reasons. Optional 10:30 re-screen (config flag).

### 2.4 Implementation (R2 §6, adopted)

- `POLARS_MAX_THREADS=2` on the execution VM (set before import). Always sort explicitly, use `group_by(..., maintain_order=True)` and end with `sort("symbol")`: **never rely on implicit order** (Polars 2.x streaming).
- **Wilder ATR** in a numba `@njit(cache=True)` kernel with the exact SMA seed. `ewm_mean` only for non-Wilder smoothing. Warm up the JIT nightly and again before 09:00.
- `join_asof(..., by="symbol", strategy="backward", tolerance="1d")` with both sides sorted.
- **Point-in-time:** every row carries `available_at`. Stage A reads only nightly state + the pre-open snapshot; Stage B adds the first 5-minute bar and RVOL. **Truncation-equivalence tests** prove no lookahead.
- **RVOL buckets:** minutes since **session open from the calendar** (handles Muhurat and special sessions; never hard-code 09:15). Missing minutes aren't zero volume; a day whose whole bucket is missing is excluded from that bucket's median.
- **Latency:** nightly precompute into `msgspec.Struct` arrays indexed by `symbol_id`. Live Stage A/B is lookups + cross-sectional ranking, expected in tens of ms (budget 1 s). Raw bars stay in Parquet.
- **Test oracles (dev only):** TA-Lib 0.6.4 ATR (`atol 1e-9`), `pandas-ta-classic` as a secondary oracle. Check aarch64/3.14 availability. `pandas-ta` and `tulipy` are not used.
- **Versions [C8]:** R2 pins `polars==2.0.0` / "DuckDB 1.x", but Phase 0 (0A) pins polars 2.2 / DuckDB 2.0. **The Phase 0 lockfile wins.**

### 2.5 Validation protocol (R2 §7, adopted; runs in Phase 6 tooling, gates the funnel before paper trading)

- **Targets (measured after 09:20 only):** primary = MFE in the gap direction ≥ 1.0 × daily ATR14 **and** session CLV(09:20–15:30) ≥ 0.60; secondary = 2R reachable with a 0.50% stop; directional efficiency as a diagnostic.
- **Baselines:** random 25 F&O stocks; top-25 RVOL (**primary baseline**); top-25 |gap|; all F&O stocks.
- **Metrics:** lift vs baseline; daily rank-IC (composite vs target); top-k precision (k = 8, 10, 25); hit rate.
- **Statistics:**
  - ≥ 12 months of data (24 preferred);
  - paired circular block bootstrap (20-day blocks, 2,000 reps, fixed seed, 95% CIs);
  - walk-forward (6-month train / 3-month test, rolling by 3);
  - **one untouched 6–12 month holdout, opened once**.
- **Gates:** lower bound of lift vs top-RVOL > 1.0; mean rank-IC lower bound > 0; top-10 precision beats top-RVOL; DSR > 0 (prefer > 0.5); report White's Reality Check / Hansen SPA.
- **Pre-registration:** thresholds and directions hashed (SHA-256) before each test; every variant tried is logged. **[C5]** "Compression as a hard filter" is pre-registered as an alternative variant, not tuned after the fact.
- **Pre-open factors (gap price from the equilibrium, POIR, IEQ-RVOL)** have no history, so they're validated **forward** (shadow mode, Phase 7). Historical tests use the 09:15 open price as the gap proxy, labelled as a proxy.

### 2.6 Tests — `tests/test_phase2_screener.py`

- Hand-computed fixtures for every factor (standard CPR, NR7, BB-bandwidth percentile, CLV, ORRS, POIR variants); Wilder ATR vs the TA-Lib oracle.
- RVOL: holidays in the window, expiry/event exclusion, < 15 valid days → NaN → excluded, Muhurat session buckets, auction haircut.
- Corporate-action adjustment (split, bonus, special dividend) on raw/adjusted pairs; PIT universe joins by ISIN across a symbol rename.
- Truncation-equivalence (no lookahead) for Stage A and Stage B inputs.
- Funnel: deterministic stable order; output ⊆ Stage A ⊆ universe; counts may be below targets; NaN renormalisation; the C1 direction rule and C2 regime rule on fixtures.
- Performance benchmark: Stage A + B on 200 symbols < 1 s on ARM64.

### 2.7 Open items

- Upstox instrument keys for the sector indices and India VIX; whether Upstox pre-open data gives the buy/sell or imbalance side (decides the POIR variant).
- Whether Upstox's corporate-actions API has multi-year history (if not, rely on the daily RSS archive going forward).
- 2D's decision rows and sources were truncated; no action needed unless the validation design is revisited.
- Funnel pass-rates: measure Stage A/B counts on replay days. If Stage A routinely yields < 10, review thresholds **through the pre-registered validation**, never ad hoc.

---

## Phase 3 — Deterministic non-repainting SMC & price-action state machine

**Window:** 09:15–15:00 IST. **Duration:** about 2.5 weeks. This is the hardest phase to get right. Budget time for visual validation.

### 3.1 Bar infrastructure (`marketdata/bar_builder.py`) **[ADDED]**
- Tick → 1m OHLCV aggregation keyed by **exchange timestamp**, not local receipt time. A bar closes on the first tick with ts ≥ boundary **or** on a wall-clock timer at boundary + 1.5 s (for illiquid symbols).
- Resample 1m → 3m/5m/15m aligned to 09:15. Only **closed** bars are emitted to the state machines.
- Handle late ticks, duplicate ticks and gaps. Persist bars to Parquet at EOD.

### 3.2 `src/smc/primitives.py` — causal primitives (numba where looping)
- **Fractal swings of order k** (k=3 on 5m/15m, k=2 on 1m). At closed bar t, pivot p = t−k:
  - SH iff `H_p > max(H_{p−k..p−1})` and `H_p ≥ max(H_{p+1..t})`
  - SL iff `L_p < min(L_{p−k..p−1})` and `L_p ≤ min(L_{p+1..t})`
  - The swing is **known at t, not at p**. Every downstream consumer uses the confirmation index `t`.
- **FVG (3-candle), at closed bar t:**
  - Bullish: `L_t > H_{t−2}` and `(C_{t−1}−O_{t−1}) > 0.7·ATR14` and `(L_t−H_{t−2}) ≥ 0.15·ATR14`. Zone `[H_{t−2}, L_t]`, `ce = (H_{t−2}+L_t)/2`.
  - Bearish is symmetric: `H_t < L_{t−2}`, `(O_{t−1}−C_{t−1}) > 0.7·ATR`, gap ≥ 0.15·ATR. Zone `[H_t, L_{t−2}]`.
  - Lifecycle: `ACTIVE → MITIGATED` (price trades through CE) `→ INVALIDATED` (a body closes beyond the distal edge). Keep a bounded deque per symbol per timeframe (maxlen configurable, for example 20).
  - ATR14 here means the **intraday ATR on that timeframe** (Wilder), computed causally.
- **Order Block:** on BULLISH_BOS/CHOCH at t that comes **with** an FVG in the impulse leg, scan back from t−1 to the leg origin for the last bearish candle `C_i < O_i` that formed or swept the local minimum. Zone: `distal = L_i`, `proximal = max(O_i, C_i)`; structural stop `= L_i − 0.15·ATR14`. Bearish is symmetric.
- **Intraday VWAP** anchored at 09:15 with ±1σ/±2σ bands. Volume-weighted variance `σ² = Σv(p−VWAP)²/Σv` is maintained incrementally, with typical price `(H+L+C)/3`.

### 3.3 `src/smc/liquidity.py`
- Levels: PDH, PDL, IBH, IBL (09:15–09:45), and EQH/EQL (two or more swing highs or lows within 0.08% tolerance).
- **Sweep:** bar t wicks beyond a level (`H_t > lvl`) and closes back inside (`C_t < lvl`), with `RVOL_t ≥ 1.5` (bar volume against the time-of-day median), **followed by** a 1m/3m CHOCH within N bars (config, for example 5) for confirmation.

### 3.4 Market-structure FSM (spec completed from the research)
- State `S ∈ {BULLISH, BEARISH, RANGING}`, external swings `SH_ext` and `SL_ext`.
- Displacement filter: `|C_t−O_t|/(H_t−L_t) ≥ 0.55` (guard H=L).
- Transitions (body close only):
  - `BULLISH & C_t > SH_ext & disp` → **BULLISH_BOS**. Set `SL_ext` to the lowest low between the prior SH_ext bar and t, and `SH_ext` to the next confirmed SH.
  - `BEARISH & C_t > SH_ext & disp` → **BULLISH_CHOCH**, S ← BULLISH.
  - Symmetric for BEARISH_BOS and BEARISH_CHOCH.
  - **[ADDED] `RANGING` (initial state, or after invalidation):** the first displacement close beyond `SH_ext` or `SL_ext` → S ← BULLISH/BEARISH and emit **BOS** (not CHOCH). Initialize `SH_ext`/`SL_ext` from the first confirmed swings of the session, or from the prior day's last swings.
  - **[ADDED]** Revert to RANGING if no BOS/CHOCH occurs for M bars and price stays inside `[SL_ext, SH_ext]` (config).

### 3.5 `src/smc/state_machine.py` — `SymbolSMCStateMachine`
- One instance per active symbol, holding per-timeframe sub-states (15m, 5m, 1m/3m).
- `update(bar: Bar, tf: TF) -> list[SMCEvent]` is incremental, O(1) amortized, with no recomputation over full history.
- **Multi-timeframe alignment → `TradeSetupCandidate`** when all of these hold:
  1. 15m structure is BULLISH (or BEARISH for shorts),
  2. 5m price taps an active OB or unmitigated FVG point of interest in the trend direction,
  3. 1m/3m gives a CHOCH in the trend direction and/or a liquidity sweep with VSA confirmation,
  4. (soft, scored later) VWAP position and CPR relation.
- Candidate fields: `symbol, direction, entry_price` (OB proximal or CE), `structural_stop_price` (OB distal − 0.15·ATR), `target_1` (nearest opposing liquidity or 1.5R), `target_2` (next HTF liquidity or 3R), `htf_structure, poi_type, rvol, vwap_zscore, cpr_relation, created_at, bar_index, setup_id (deterministic hash)`.
- **Dedup:** the same POI can't fire twice. There is a cooldown per symbol after a stop-out.

### 3.6 Tests — `tests/test_phase3_smc_causal.py`
- **The key non-repainting test:** for t = 1..N, feed bars incrementally and record the events. Separately, run on `bars[:t]` from scratch for each t. Assert the event sequences are **identical**. Run it over 50+ random synthetic series (hypothesis) and real recorded days.
- Swing detection on hand-crafted fixtures, including equal highs (≥ vs > edge cases).
- FVG detection thresholds and the lifecycle transitions.
- OB extraction picks the correct last opposite candle.
- BOS vs CHOCH, including the RANGING bootstrap.
- VWAP and bands against a reference pandas computation.
- Liquidity sweep requires both the close back inside and RVOL.
- **[ADDED] Visual QA tool:** `scripts/plot_smc.py` renders a day with the swings, FVG/OB zones, BOS/CHOCH labels and candidate markers (plotly → HTML), so you can check the geometry by eye on 20+ sample days before signing off.

---

## Phase 4 — Decision orchestrator & bounded LLM sanity gate

**Duration:** about 1 week. **[DEVIATION]** A plain async pipeline replaces LangGraph (D10). The state schema and node semantics are kept exactly.

### 4.1 `src/agents/schemas.py` (second part)
- `TradeSetupCandidate` (Phase 3 fields), `LLMAuditVerdict(contradicts_setup: bool, severity: Literal["NONE","LOW","HIGH"], reason: constr(max_length=200), cited_filing_ids: list[str])`, `ExecutionDecision(action: Literal["EXECUTE","REJECT"], reason_code: str, confluence_score: float, components: dict[str,float], setup_id, decided_at)`.
- `TradingDecisionState` matches the research's `TradingGraphState`: setup, catalyst_scorecard, orderbook_imbalance, confluence_score, llm_audit_verdict, final_decision.

### 4.2 `src/decision/pipeline.py`
- **Node 1 `fast_context_enrichment` (deterministic, < 5 ms):**
  - Read the scorecard from Valkey (or the local snapshot), sector index alignment, and L2 imbalance `(ΣV_bid − ΣV_ask)/(ΣV_bid + ΣV_ask)` over levels within the POI zone (20-depth if available, else 5).
  - **Vetoes:** `REJECT_EVENT_VETO` (`event_risk_veto`), `REJECT_TOXIC`, `REJECT_ENTRY_CUTOFF` (now ≥ the computed entry cutoff from Phase 5.6; under CAS v1 dates in backtests, 14:30 for CAS-eligible and 14:45 for non-CAS), `REJECT_STOP_TOO_TIGHT` (< 0.50%), `REJECT_HALTED` (health), `REJECT_PRICE_BAND` (entry or stop outside the circuit band) **[ADDED]**, `REJECT_STALE_DATA` (last tick older than 5 s) **[ADDED]**.
- **Node 2 `confluence_scorer` (deterministic, < 2 ms)**, total 0–100:
  - HTF/MTF structure alignment + narrow CPR/NR7 regime: up to 30
  - LTF sweep + CHOCH + FVG displacement magnitude: up to 25
  - RVOL (≥ 1.8) + L2 imbalance + VWAP position: up to 25
  - Catalyst direction/confidence + FII regime alignment: up to 20
  - The sub-score functions are piecewise-linear and their weights live in `strategy.yaml` (walk-forward tunable). **Gate: ≥ 70.**
- **Node 3 `news_verdict`:**
  - **Primary path [DEVIATION]:** `agents/news_verdict.py` runs **when a new filing or headline for a watchlist symbol arrives** (polled every 2–5 min). It calls Claude once with the filing and the symbol's current SMC bias, and writes `verdict:{date}:{symbol}` to Valkey. The pipeline only **reads** this (< 2 ms). A `HIGH` severity contradiction rejects (`REJECT_NEWS_CONTRADICTION`), and `LOW` subtracts points.
  - **Fallback path (research behaviour, feature-flagged):** if a day-of filing exists but no verdict is cached yet, make an inline call under `asyncio.wait_for(…, 0.75)`. On timeout, log, use the deterministic score and **don't drop the trade** (research rule). A config option `on_news_timeout: proceed|skip` lets you choose the stricter behaviour.
- The output is `ExecutionDecision`, persisted to `decisions` with all components, for explainability and the copilot.

### 4.3 Tests — `tests/test_phase4_orchestrator.py`
- Normal pass-through ≥ 70 → EXECUTE.
- Toxic catalyst → REJECT_EVENT_VETO / REJECT_TOXIC.
- One minute after the computed entry cutoff → REJECT_ENTRY_CUTOFF. Replaying a CAS v1 date: 14:30:01 rejects a CAS stock and allows a non-CAS stock.
- Inline LLM timeout at 750 ms falls back to the deterministic score, and the trade proceeds.
- Precomputed HIGH contradiction → reject.
- Valkey down → snapshot used; snapshot missing → NEUTRAL mode, and the decision still completes.
- Latency benchmark: p99 of Nodes 1 and 2 under 10 ms on 10 symbols.

---

## Phase 5 — Friction-adjusted risk engine, broker adapters & CAS-aware execution router

**Duration:** about 3 weeks. This is the most safety-critical phase.

### 5.1 `src/risk/cost_model.py`
Exact round-trip functions. Rates come from `rules_for(trade_date)`. Inputs and outputs are **integer paise**; the arithmetic inside is `Decimal` with ROUND_HALF_UP (Phase 0.4). Rounding follows the broker's contract-note convention (verify against a real contract note in Phase 6).
- `calc_equity_intraday_cost(buy_price, sell_price, qty, brokerage_cap=20.0)`
  - brokerage = Σ legs `min(0.0003·leg_turnover, 20)`
  - STT = `0.00025 · sell_turnover`
  - exch = `0.0000307 · total_turnover`
  - SEBI = `0.000001 · total_turnover`
  - stamp = `0.00003 · buy_turnover`
  - GST = `0.18 · (brokerage + exch + SEBI)`
- `calc_futures_cost(...)`: STT `0.0005·sell`, exch `0.0000183·total`, stamp `0.00002·buy`, brokerage min(0.03%, 20)/leg, plus SEBI and GST.
- `calc_options_cost(buy_prem, sell_prem, qty, brokerage_flat=20.0)`: STT `0.0015·sell_premium`, exch `0.0003553·premium_total`, stamp `0.00003·buy_premium`, plus SEBI and GST. Exercise STT on intrinsic value is a separate function.
- `slippage(notional, per_leg=0.00025)` is configurable, and per-symbol overrides are learned in Phase 6.
- `round_trip_friction(entry, stop, qty, segment) -> Friction(statutory, slippage, total, in_R)`.
- Brokerage is a **per-broker plugin** (Zerodha, Dhan, Upstox ₹10 promo, and so on).

### 5.2 `src/risk/position_sizer.py`
- Inputs: equity E, `f_risk` (default 0.0075), entry, stop, segment, instrument.
- Steps:
  1. `d_stop = |entry − stop| / entry`. If < 0.0050, return `STOP_TOO_TIGHT_FRICTION_TRAP`.
  2. `1R = E · f_risk`.
  3. Solve for the **largest integer Q** with `Q·|entry−stop| + F(Q) ≤ 1R`. F is piecewise because of the ₹20 brokerage cap, so use a binary search over Q ∈ [0, Q_max] rather than a closed form.
  4. `friction_R = F(Q)/1R`. Reject if > 0.20 (`FRICTION_TOO_HIGH`). Above 0.18, accept with a warning flag.
  5. Cap Q by available margin: `Q·entry ≤ available_margin · MIS_leverage(symbol)` (per-stock leverage from the broker's margin API (V21), **not** a fixed 5×) and `notional ≤ 25% of total margin capacity`.
  6. Q in lot multiples for F&O. Q ≥ 1, else `QTY_ZERO`.
- Output: `SizedOrder(qty, risk_rupees, friction, warnings)` or a typed `Rejection`.

### 5.3 `src/risk/portfolio_guard.py`
- **Heat:** Σ open *unprotected* R ≤ 2.25R. Max 3 concurrent positions. **Max 1 position per NSE sector.**
- A position whose stop is at or beyond breakeven counts as 0 unprotected R (configurable).
- **Daily kill switch:** if realized + unrealized net P&L (after costs) ≤ −2.5R **or** ≤ −2.0% of equity, **or** after 3 consecutive full stop-outs, `activate_kill_switch()`:
  1. cancel all pending entry orders
  2. flatten intraday positions with marketable limit orders (escalation ladder §5.5)
  3. lock routing until the next trading day (persisted, so a process restart doesn't clear it)
  4. call the broker-native kill switch if available (Dhan `/killswitch`), optionally
  5. send a high-priority alert
- **[ADDED]** A manual kill switch is available from the dashboard, Telegram `/kill`, and a CLI. It needs **no** confirmation to activate and confirmation to release (next day only).
- **[ADDED]** Daily trade-count cap (for example 6) and max loss per symbol per day (1R, after which the symbol is blocked).

### 5.4 Broker adapter layer (`src/execution/adapters/`)
- `BrokerExecutionAdapter` = the **`BrokerGateway` protocol defined in Phase 0.15** (this phase adds the live implementations):
  - `login()`, `session_valid()`, `place_order(req) -> BrokerOrderId`, `modify_order()`, `cancel_order()`, `order_book()`, `positions()`, `funds()`, `margin_for(symbol, qty, side)`, `subscribe_order_updates(cb)`, `kill_switch()` (optional), `capabilities` (MPP support, max modifications, rate limits from `broker_limits.yaml`).
- Concrete adapters, built in this order (D1): **first your chosen execution broker**, then `PaperAdapter` (Phase 7), then the others.
  - `DhanHQAdapter` (20/200-level depth, `/killswitch`, CAS feed)
  - `FyersV3Adapter` (`/api/v3/orders/async`, order socket, `isCasEligible`, CAS status enums)
  - `ZerodhaKiteAdapter`, `AngelSmartAPIAdapter` (strict modification governor: under 20/order and 800/hr)
  - `UpstoxAdapter`
- Each adapter tags orders with an idempotent client order ID (`tag`/`correlation_id`) = `hash(setup_id, leg, attempt)`.
- **[ADDED by 0B] Per-broker order rules in `capabilities`:** Angel One bans MARKET and IOC (send LIMIT / SL-LIMIT only); Zerodha and Upstox need a non-zero `market_protection` for any market-type order (the system sends none); Dhan and FYERS auto-convert to MPP. Kill-switch API: Dhan, FYERS, Upstox yes; Zerodha and Angel no, so the internal flatten routine is the only kill switch there. Token expiry per broker (Angel 00:00, Upstox 03:30, Zerodha 06:00, FYERS 06:30, Dhan 24 h).
- `DataFeedAdapter` is separate (D2), so data and execution brokers can differ.

### 5.5 Execution core
- **`static_ip.py`** `verify_static_ip()`: query 2 independent public-IP services and require agreement. It must equal the primary or secondary whitelisted IP. Re-check every 15 min. On a mismatch, lock routing and alert.
- **`session_manager.py`:** daily login state machine `LOGGED_OUT → AUTHENTICATING → ACTIVE → EXPIRED`. The token is encrypted at rest by `TokenVault` (AES-256-GCM, AAD `env:broker:trading_date`, key from SSM; see Phase 0.12), valid only for the current trading date, and wiped at 23:59.
  - **Login mode per broker (V20 / D14):** automated TOTP **only** for Dhan (`generateAccessToken`) and Angel One (`loginByPassword`), which officially support it. **Assisted login** for Zerodha, Upstox and FYERS, whose terms forbid automation or require interactive 2FA: at 08:30, send a Telegram message with the broker OAuth URL. You complete login and 2FA on your phone, and the redirect callback (FastAPI endpoint on the execution node) captures the token.
- **`rate_limiter.py`:** async token bucket at 8.0 tokens/s per segment, plus per-broker per-minute and per-day budgets (for example Dhan 7,000/day). **Never** come within 2 breaches of a FYERS per-minute limit (track breaches and halt at 1).
- **`mod_governor.py`:** counters per order (hard cap 20) and per rolling hour (hard cap 800), persisted in Valkey. When a budget is exhausted, the trailing manager stops modifying and relies on the existing stop.
- **[ADDED by 0B] OTR guard** (NSE/SURV/74008 applies to retail API orders):
  - **never send a modification that changes neither price nor quantity** (rejected locally);
  - track the daily (orders + modifications + cancels) / trades ratio per symbol; warn above 20 and stop new entries in that symbol above 40, far below the 50:1 fee threshold;
  - log a monthly per-symbol ratio report.
- **`order_synth.py`:** `limit = round_to_tick(ltp·(1 ± buffer), instrument.tick_size)`. Buffer defaults to 0.1–0.3% from config, depth-aware: use the best opposite price + k ticks if the book is available. Clamp to the circuit band. Use the broker's MPP order type when the adapter supports it. **The adapter asserts it never sends MARKET** (L6).
- **`order_state.py`** **[ADDED]**: order FSM `NEW → SENT → ACK → PARTIAL → FILLED | CANCELLED | REJECTED | EXPIRED`, driven by broker order-socket updates with REST polling as a fallback. It handles partial fills: the protective stop is sized to the filled quantity, and an unfilled remainder is cancelled after a TTL.
- **Entry flow:** marketable limit entry → on fill, place the protective SL order immediately (SL-limit with a trigger; some brokers forbid SL-M for algos, so check) → targets as limit orders, or managed internally (T1 partial exit 50% then move stop to breakeven, T2 for the remainder; configurable).
- **Exit escalation ladder:** marketable limit at buffer b → after 3 s unfilled, modify to 2b → after 3 s, 4b or broker MPP → after 10 s total, page the user. Each step counts against the modification budget.
- **`position_book.py`:** internal positions reconciled with `broker.positions()` every 60 s. **On mismatch, set TRADING_HALTED (L13)** and alert.
- **`trailing.py`:** trails only on a **closed** 1m/5m bar and only when price has advanced ≥ 0.5·ATR14 since the last trail. Methods: structure-based (below the last confirmed 1m/5m higher low) or ATR chandelier (config).
- **`gateway.py`** is the only path to adapters. It checks, in order: mode, health, kill switch, static IP, session, rate limit, modification budget, and the audit write. Then it sends.
- **Crash recovery** **[ADDED]**: on startup, load the order book and positions from the broker, rebuild the internal state, re-attach stops for any position without one (**immediately**), and resume. Test this with a "kill -9 mid-trade" integration test.

### 5.6 `src/execution/eod_scheduler.py` — EOD square-off (rules- and broker-driven)

> **[CHANGED by 0B]** CAS v2 (from 2026-12-07) brings back 15:30 continuous trading for **all** cash stocks, so the CAS/non-CAS split no longer drives the live schedule. The binding constraint is now the **chosen broker's MIS auto-square-off time**: square-off fees run ₹0–₹88.50 per order, and Groww charges per position. All times are computed, not hard-coded.

- **Inputs:** `rules_for(today)` (exchange session times by regime) and `broker_mis_cutoffs[broker][class]` (from `config/broker_limits.yaml`, versioned by date like the market rules; class = CAS stock, non-CAS stock, F&O MIS).
- **Computed times:**
  - `entry_cutoff = min(cutoff over classes held) − entry_buffer` (default 35 min);
  - `squareoff_start = cutoff − 15 min`;
  - `squareoff_deadline = cutoff − 10 min`;
  - `assert_flat = cutoff − 5 min`.

  A validator rejects any configuration where `squareoff_deadline ≥ exchange CTS end` or `≥ broker cutoff`.
- **CAS v1 dates (2026-08-03 → 2026-12-06)** are kept only for backtests and replays: F&O cash stocks stopped at 15:15, so cutoffs then were 14:30 entry and 15:00–15:02 square-off, with SL/iceberg orders cancelled at 15:15.
- **Square-off procedure:** cancel the position's resting SL order **first** (to avoid double fills), then exit worst P&L first through the escalation ladder at ≤ 8 OPS. Treat `ORDER_ALREADY_CANCELLED` / `INVALID_ORDER_STATE` as success.
- **F&O (when enabled):** stock F&O and non-expiring index F&O trade until 15:45; **expiring index contracts stop at 15:30 on expiry day**. The derivatives square-off uses the same formula with the broker's F&O MIS cutoff, plus an expiry-day override.
- **Special sessions** (Muhurat and similar) take their times from `nse_calendar_overrides.yaml`. If a special session has no confirmed broker cutoff, **no new entries** are allowed that day.
- **Until each broker publishes its post-7-Dec cutoffs**, `broker_limits.yaml` holds conservative placeholders (cutoff 15:20), giving entry cutoff 14:45 and square-off 15:05–15:10. Replace them with the published values (re-check scheduled for early December 2026).
- A unit test pins the computed times for each regime and broker using the verified values from 0B.

### 5.7 Tests — `tests/test_phase5_risk_and_execution.py`
- Cost model reproduces **3+ real contract notes / broker calculator outputs** to ±₹0.05 per component (equity intraday; futures and options once enabled).
- Stop floor: 0.49% rejected, 0.50% accepted.
- Sizer: the loss including friction never exceeds 1R (hypothesis property test over random prices, stops and equity). The ₹20 cap boundary is handled. The margin cap binds correctly.
- Heat and sector limits; the kill switch fires at −2.5R and after 3 consecutive losses; the kill-switch lock survives a restart.
- Rate limiter: 100 burst orders spread to ≤ 8/s. The modification governor blocks the 21st modification and the 801st in an hour.
- Order synth: correct tick rounding for 0.01 and 0.05 ticks; band clamping; **never MARKET**.
- Static IP mismatch → routing locked.
- EOD scheduler with `SimClock`: on a CAS v2 date, the computed square-off (broker cutoff − 15 min) flattens all MIS positions and `assert_flat` passes. On a CAS v1 replay date, CAS symbols square off at 15:00–15:02 and non-CAS symbols later. A configuration whose deadline is at or after the broker cutoff is rejected.
- Partial fill → stop quantity equals the filled quantity.
- Crash-recovery integration test with a mocked broker.

---

## Phase 6 — Walk-forward backtester, EOD netting auditor & episodic reflection loop

**Duration:** about 2.5 weeks.

### 6.1 `src/backtest/sim_broker.py` & `walk_forward_engine.py`
- **Event-driven, bar-by-bar.** The same `SymbolSMCStateMachine`, `DecisionPipeline` (with recorded or NEUTRAL scorecards), `PositionSizer`, `PortfolioGuard`, `EODScheduler` and `cost_model` code paths as live trading. Only `Clock`, `DataFeed` and `BrokerAdapter` are swapped. **No separate "backtest version" of any strategy logic.**
- **Fill model:**
  - Marketable limit fills at `min(limit, next_bar_open ± slippage)` if the next bar's range touches the limit, otherwise unfilled.
  - Stops fill at the stop price ± slippage, **or at the open if the bar gaps through**.
  - When both the stop and target sit inside the same bar, assume the stop hit first (conservative), or use 1m data to resolve it when trading 5m.
  - Slippage is 0.025%/leg by default.
- Apply the session schedule **in force on each simulated date** (`rules_for(date)`): pre-CAS (before 2026-08-03), CAS v1 (2026-08-03 → 2026-12-06, F&O cash stocks stop at 15:15) and CAS v2 (from 2026-12-07, 15:30 for all). Use the broker cutoffs valid on that date.
- **EOD netting:** compute daily tax and brokerage per the netting rules (same-day buy and sell in the same scrip are netted as intraday). The ledger is built per day and per scrip.
- **Walk-forward:** rolling windows of 60 trading days in-sample (parameter calibration over the bounded grid in `strategy.yaml`) and 20 days out-of-sample. Report out-of-sample results only, concatenated.
- **Metrics:** net profit factor (after taxes), expectancy E[R], max drawdown in R, Sharpe and Sortino (daily), win rate by IST hour bucket, average friction in R, trades/day, exposure, MAE/MFE distribution, results by setup archetype and by CAS/non-CAS class.
- **[ADDED] Overfitting guards:** cap the parameter grid size; report the out-of-sample/in-sample degradation ratio; run a Monte Carlo reshuffle of trade order for the drawdown distribution; deflated Sharpe if the grid is large.
- **[ADDED] Data reality:** survivorship (include symbols that left the F&O list during the window), and corporate actions.
- Output: an HTML report per run (plotly) plus JSON metrics stored in Postgres for comparison between runs.

### 6.2 `src/post_market/eod_reconciler_and_reflection.py`
- **Contract-note parsing** (broker PDF/CSV, or a broker API if available): match fills to internal orders by exchange order ID.
- **Reconciliation report:** missing or extra fills, quantity or price mismatches, and the cost-model error per trade (our estimate against the contract note). Alert if the error exceeds ₹1/trade on average.
- **[ADDED by 0B] Tax ledger export:** under the Income-tax Act 2025 (from tax year 2026-27), intraday equity is speculative business income. The export holds daily turnover (sum of absolute trade P&L, ICAI method), STT and other charges as deductible expenses, and loss carry-forward tracking (4 years). It's CA-friendly CSV, for information only and not tax advice.
- **Realized slippage** against the expected marketable-limit slippage, per symbol and per time bucket. Feeds per-symbol slippage overrides (bounded) into the cost model.
- **Reflection agent** (Claude, async, after the close): for each completed trade, store structured telemetry (`setup type, CPR regime, RVOL, scorecard, confluence components, MAE, MFE, outcome R, hold time, exit reason`) plus a short LLM-written lesson in `episodic_memory` (pgvector).
- **Prior updates:** a deterministic **Bayesian (Beta) win-rate prior per setup archetype**, updated from outcomes. This may adjust the *confluence score's archetype weight* within a bounded range (for example ±10 points). It must **never** change risk limits, the stop floor or the kill switch (research rule; enforced by `import-linter` and a test).

### 6.3 `src/main.py` — daily lifecycle orchestrator
- An `AsyncScheduler` job graph per §8 (the Phase 0.5 scheduler driven by the injected Clock), running 08:00–16:05 (and 21:00 nightly jobs). The same job graph runs under `SimClock` in replays.
- Modes: `--mode backtest|paper|shadow|assisted|auto`, `--date` for replay.
- Graceful shutdown on SIGTERM: stop new entries, keep protective stops in place at the broker, flush the audit log.

### 6.4 Tests — `tests/test_phase6_backtest_and_lifecycle.py`
- End-to-end simulated days for each regime (pre-CAS, CAS v1, CAS v2) with CAS and non-CAS symbols. All positions are flat by the computed deadline. Costs match the cost model. P&L adds up.
- Backtest determinism: the same input gives byte-identical output.
- **Live/backtest parity:** replay a recorded paper day through the backtester and compare signals (must be identical) and fills (within the fill-model tolerance).
- Rules by date: a 2025 trade uses 2025 STT and the pre-CAS schedule.
- Reflection never mutates `risk.yaml` values (assert).

---

## Phase 7 — Paper trading & shadow mode **[ADDED]**

**Duration:** about 1 week to build, then **at least 4–6 weeks** of running.

- `PaperAdapter` implements `BrokerExecutionAdapter` with the same fill model as `sim_broker`, but against the **live** data feed (L2-aware: fills only if the limit crosses the best opposite price; partial fills by displayed quantity).
- Runs the full live pipeline: login (data only), static-IP check skipped in paper mode, all risk and EOD logic.
- **Shadow mode:** the real execution adapter is connected and logged in, and the gateway builds the exact order payloads but **does not send them**. It records what would have been sent. This validates payload formats, tick rounding and band clamps against the real instrument data.
- **Daily paper report:** trades, E[R], friction R, a comparison with what the backtester predicts for the same day (parity), and slippage assumptions against the live order book.
- **Exit criteria to move to Assisted (Phase 10):** at least 20 trading days and at least 40 paper trades; out-of-sample E[R] > 0.15R after costs; friction ≤ 0.18R on average; zero unexplained reconciliation errors; zero EOD-schedule violations; backtest/paper parity drift within tolerance.

---

## Phase 8 — Dashboard, alerts, human-in-the-loop & AI copilot **[ADDED]**

**Duration:** about 2–3 weeks. These are the "AI-assisted app" surfaces.

### 8.1 Backend (`src/api/`, FastAPI)
- Auth: a single user, passkey or TOTP login. Reachable only over Tailscale/WireGuard or an IP allowlist. **Never** exposed publicly without auth.
- REST endpoints: `/health`, `/session`, `/watchlist` (Stage A/B with reasons), `/scorecards`, `/signals`, `/decisions/{id}` (full component breakdown), `/orders`, `/positions`, `/pnl/today`, `/risk` (heat, DD, kill-switch state), `/backtests`, `/audit`.
- Actions: `POST /approve/{decision_id}`, `POST /reject/{decision_id}`, `POST /kill`, `POST /mode` (only to a lower autonomy level intraday), `POST /flatten/{symbol}`.
- WebSocket `/ws` pushes the Valkey Streams (signals, orders, alerts, P&L ticks).

### 8.2 Frontend (`web/`, React + Vite + TS)
- **Pre-market view:** login status, static-IP status, catalyst scorecards (sortable; rationale plus links to the cited filings), FII/DII regime, Stage A list.
- **Live view:** 6–8 symbol tiles with a Lightweight Charts candlestick and an SMC overlay (swings, OB/FVG boxes, VWAP bands, CPR, PDH/PDL/IB levels), state badges, setups as they form, and confluence score bars.
- **Approval queue (Assisted mode):** card per decision showing entry, stop, targets, qty, ₹ risk, friction R, score components and catalyst summary, with **Approve / Reject** buttons and a countdown TTL (default 60 s; it expires to REJECT, and the price must still be valid when you approve).
- **Positions & risk panel:** open R, heat gauge, daily P&L in R and ₹, distance to the kill switch, and a big red **KILL** button.
- **Journal & analytics:** trades with MAE/MFE, archetype stats, backtest run comparison, slippage charts.
- **Settings:** read-only view of `market_rules.yaml` with verification dates. Risk parameters are editable **only outside market hours** and every change is audited.

### 8.3 Telegram bot (`src/alerts/telegram_bot.py`)
- Alerts: login needed (with link), IP mismatch, halted (with reason), approval requests (inline Approve/Reject), fills, stop hits, kill switch, EOD summary.
- Commands: `/status`, `/pnl`, `/positions`, `/kill`, `/flat SYMBOL`, `/pause`, `/resume`.
- Only accept messages from your chat ID. Approval callbacks carry a signed, expiring token.

### 8.4 AI copilot (`src/copilot/`)
- **Read-only** Q&A with Claude (`claude-opus-5-5`), using tools that query the audit log, decisions, trades, scorecards, episodic memory and backtest results. Example questions: "Why did we skip TATAMOTORS at 10:42?", "Which setup archetype lost most this month?", "Summarise today".
- Tools are SQL views with a strict schema (no write tools, no order tools). This keeps the AI explaining decisions, not making them (L1).
- Optional: a daily pre-market brief and a post-market journal generated by the copilot and sent to Telegram.

### 8.5 Tests
- API contract tests; approval TTL expiry; a stale-price approval is rejected; kill works from all three surfaces; Telegram ignores unknown chat IDs; the copilot has no write path (static check).

---

## Phase 9 — Deployment, operations & observability **[ADDED]**

> **Rewritten 2026-11-28 for the zero-budget rule** (Phase 1 research chunk 1F, R1 §11). AWS is replaced by **OCI Always Free (execution)** plus your **home PC (research)**, with a target of **₹0/month**. Phase 0 builds the plumbing (images, CI, observability code); this phase provisions it and rehearses operations.

**Duration:** about 1.5 weeks.

- **Execution node: OCI Always Free, Mumbai (`ap-mumbai-1`)**
  - `VM.Standard.A1.Flex` (ARM64), 2 OCPU / 8–12 GB RAM, about 50 GB boot volume, Ubuntu 24.04.
  - A **Reserved Public IPv4** attached to the VNIC and whitelisted at the broker (register a secondary IP too if the broker allows).
  - Upgrade the account to **Pay-As-You-Go**, staying inside the Always Free shapes, to avoid idle-instance reclamation. Set a **₹1 budget alert**.
  - Security list allows **no inbound** traffic except Tailscale/WireGuard; SSH only over the tunnel.
  - Runs Postgres 18 + Valkey 8.1 + engine + API + bot under one systemd-supervised compose project. **₹0/month.**
  - ⚠️ Signup needs a card that passes OCI verification (refundable hold), and Mumbai A1 capacity can be scarce. Both are open items to check first.
  - Fallback if OCI fails: home PC + a static IP from the ISP (≈ ₹100–600/month), which breaks the zero-budget rule, so treat it as a last resort.
- **Research node: your home PC.** Runs the Phase 1 pipeline (pre-market), research Postgres + pgvector, the Parquet/DuckDB lake, local Ollama, and backtests. It needs to be **on from about 07:45 to 09:15** on trading days (Stage 0 runs the previous evening at 20:30). It's not needed during market hours, because the intraday RSS loop can run on OCI (Phase 1.2). Joined to OCI over **Tailscale (free tier)**.
- **Provisioning as code:** OCI Terraform provider or a scripted runbook for the VCN, instance, reserved IP, Object Storage buckets and budget alert. Plus a host bootstrap script (Docker, chrony, Tailscale, users, firewall).
- **Time sync:** chrony against OCI's NTP service, plus a public pool as fallback. The 08:45 pre-market gate halts trading if skew exceeds 100 ms.
- **Secrets:** **`sops` + `age`**. Encrypted files live in git; the age key sits on the VM at `/etc/tradeassist/age.key` (mode 0400) with an **offline backup**. A systemd pre-start step decrypts into **tmpfs** `/run/tradeassist-secrets`. Alternative: OCI Vault (Always Free, up to 150 secrets).
- **Backups & audit archive:**
  - **5-year audit archive:** daily audit Parquet goes to an **OCI Object Storage bucket with a locked retention rule** (1,826 days, WORM). Keep the total under the free tier (expected < 5 GB over 5 years).
  - **DB backups:** daily encrypted `pg_dump` (14–30 day rolling) to **Cloudflare R2 free (10 GB)** or **Backblaze B2 free (10 GB)**, the off-Oracle copy. Set a usage alert, because both bill automatically above the free tier.
  - **Restore drill:** monthly, into a scratch container, running `verify_audit_chain.py` on the restored copy.
  - PDFs and the lake stay on the home PC's disk (with an external-drive copy).
- **Monitoring (all free tiers):**
  - `prometheus-client` metrics + `structlog` JSON shipped to **Grafana Cloud free** (14-day retention);
  - **Sentry Developer free** (on-demand billing **off**);
  - **Healthchecks.io free** as the dead-man's switch (pings at 09:05:30, 09:12:30 and every few minutes during market hours);
  - **Telegram bot** for all alerts. Running local Prometheus/Alertmanager on OCI is optional; if the VM dies, Healthchecks.io + Grafana Cloud still alert.
- **Alert rules:**
  - no ticks for 30 s during market hours;
  - WS disconnected for more than 10 s;
  - login not done by 09:00;
  - IP mismatch;
  - scorecards missing or `_meta.overall_health = HALT` at 09:05;
  - reconciliation mismatch;
  - halted (never throttled);
  - disk above 80%;
  - clock skew above 100 ms;
  - free-tier quota above 80% (LLM, R2/B2, Object Storage);
  - instrument-master gate failure.
- **Runbooks** (`docs/runbooks/`):
  - halt-and-recovery;
  - login failure;
  - broker outage mid-position (manual flatten in the app or the broker kill switch where one exists);
  - **OCI instance reclaimed / capacity loss** (rebuild script + reserved IP re-attach);
  - static-IP change (weekly limit);
  - kill-switch release;
  - NSE files/RSS unavailable or changed;
  - market-rule change;
  - holiday/special-session update;
  - **home PC down before the open** (trade with rule-only/NEUTRAL scorecards or skip the day; configurable);
  - quarterly re-verification.
- **Scheduled maintenance:**
  - nightly 22:00 data-source canary;
  - monthly next audit partition;
  - monthly exchange-circular review;
  - free-tier limit review (LLM providers change limits and model IDs often);
  - quarterly re-verification;
  - annual holiday-calendar load;
  - patch updates outside market hours.
- **CI/CD:** private GitHub repo on GitHub Actions free (2,000 min/month). Deploy by **SSH over Tailscale + `docker compose pull/up`** after 16:15 IST, with the market-hours freeze enforced. Images are built on the VM or in CI; avoid private-registry costs. Roll back by redeploying the previous image tag.
- **Later (once strategies are live):** a shadow-paper container on the home PC or a second A1 instance runs the same release against live feeds for one full session before promotion.

---

## Phase 10 — Go-live graduation **[ADDED]**

| Stage | Entry criteria | Capital / limits | Exit criteria |
|---|---|---|---|
| **Assisted-1** | Phase 7 exit criteria met; all runbooks rehearsed; manual kill tested live with no position | 25% of planned capital, 0.25% risk/trade, max 2 positions, you approve every order | 20 trading days, no operational incidents, live slippage within 1.5× of the model |
| **Assisted-2** | Assisted-1 passed | 50% capital, 0.5% risk, max 3 positions | 20 days, live E[R] within the backtest's confidence band |
| **Auto-bounded** | Assisted-2 passed; your explicit sign-off | 100% planned capital, 0.75% risk; auto only for setups with score ≥ 80, others still need approval | Ongoing; weekly review |
| **Demotion rules** | Any of: DD > 8R from peak, 2 kill-switch days in a week, reconciliation error, rule change detected | Drop one stage automatically | — |

**Compliance checklist before the first live order:**
- [ ] Static IP whitelisted with the broker, and `verify_static_ip()` passes from the execution node
- [ ] Broker API/algo terms reviewed: login mode matches the broker's terms (D14)? Algo tagging handled by the broker?
- [ ] **Tech-savvy client undertaking signed** with the broker (required since BSE notice 2026-11-23 to get static-IP API access; it waives exchange grievance recourse for losses from your own algo logic)
- [ ] OTR guard active (no no-op modifications; per-symbol ratio monitor)
- [ ] Data sources match D15 (NSE website JSON API disabled unless you opted in)
- [ ] Order rate stays under 10 OPS by construction (limiter at 8)
- [ ] No MARKET order type is reachable in code (test plus grep)
- [ ] The system is used **only for your own account**. It is not offered to anyone else (that would make it a black-box algo and require SEBI RA registration, empanelment and exchange approval).
- [ ] Audit log retention is configured
- [ ] Tax treatment: intraday equity is speculative business income. The ledger exports to your CA-friendly format.

---

## 20. Testing strategy

| Layer | What | Tools |
|---|---|---|
| Unit | Every formula (CPR, ATR, RVOL, RRF, costs, sizing), FSMs | pytest, hypothesis |
| Property | Sizer never exceeds 1R; funnel subset relations; SMC causality | hypothesis |
| Golden | NSE and broker payload parsing against recorded files | pytest + `tests/golden/` |
| Causality | Incremental vs batch SMC equality (Phase 3) | custom harness |
| Time | Every cutoff and scheduler job with `SimClock` | time-machine |
| Integration | Mocked broker (respx) for the full order lifecycle, partial fills, rejects, crash recovery | pytest-asyncio |
| Replay | Recorded live days replayed through the engine; parity with the backtester | scripts/replay_day.py |
| Chaos | Kill Valkey / WS / Postgres mid-session; SIGTERM with working orders; boot with halt sentinel present; assert fail-closed and protective stops intact | docker-compose + pytest |
| Snapshot | Broker master normalization, fee breakdowns, payload shapes | syrupy |
| Performance | p99 tick→decision < 50 ms for 10 symbols; bar close → candidate < 5 ms | pytest-benchmark |
| Static | mypy strict, ruff, import-linter (neuro-symbolic boundary), no-MARKET grep, no-naive-datetime grep | CI |

Coverage target (updated by 0A; enforced by `scripts/check_pkg_coverage.py`): **≥ 95% branch** on `domain.risk`, `domain.orders`, `domain.money`, `core.clock`; **≥ 90%** on `domain.smc` and `domain.screener`; **≥ 85%** on `adapters`, `infrastructure.db`, `infrastructure.instruments`; **≥ 80%** overall.

---

## 21. Risk register

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R01 | A regulatory constant in the research is wrong or changes | High | High | §3 verification, dated YAML rules, quarterly re-check, fail-closed on unknowns |
| R02 | The strategy has no edge after costs | **High** | High | Walk-forward out-of-sample gate, paper for 4–6 weeks before capital, staged go-live with demotion rules |
| R03 | Broker API outage or WS drop mid-position | Medium | High | Stops resting **at the broker** (not only internal), reconnect logic, manual-flatten runbook, alerting |
| R04 | Rate-limit or modification ban (FYERS day ban, Angel 403) | Medium | High | Governor with caps well below the limits, trailing on candle close only, breach tracking |
| R05 | Static IP change needed (weekly limit) | Low | High | OCI Reserved Public IPv4 (survives instance rebuilds), secondary IP registered, runbook |
| R06 | Automated login breaches broker terms | Low (after 0B) | Medium | Automated TOTP only on brokers that officially support it (Dhan, Angel); assisted login elsewhere (D14) |
| R07 | NSE website scraping blocked or terms issue | High | Medium | Broker data APIs first, scraping only as a supplement, polite rate limits, degrade to NEUTRAL, nightly canary |
| R08 | LLM hallucination in catalyst scoring | Medium | Medium | Enum-only outputs, citation validation, deterministic veto rules, bounded score weight (≤ 20 pts), no LLM math |
| R09 | Look-ahead bias in SMC or backtests | Medium | High | Causality test, shared code path live and backtest, bar timestamps by exchange time |
| R10 | Crash with open positions and no stop | Low | Critical | Stops placed immediately on fill, startup reconciliation re-attaches stops, position mismatch halts trading |
| R11 | CAS-window mishandling (SL purged at 15:15) | Medium | High | Square-off by 15:02, assert flat at 15:05 for CAS symbols, alert |
| R12 | Overfitting during walk-forward | High | Medium | Small grids, out-of-sample-only reporting, deflated Sharpe, Monte Carlo drawdown |
| R13 | Secret leakage (API keys, TOTP) | Low | Critical | Secrets manager, log redaction, no secrets in git (pre-commit `detect-secrets`) |
| R14 | Human approval latency causes stale entries | Medium | Low | TTL plus price re-check at approval time |
| R15 | LLM cost overrun | Low | Low | Skip the LLM for symbols with no filings, prompt caching, daily budget alert |
| R16 **[0A]** | NSE blocks cloud IPs even for public files | Medium | Medium | Research node off AWS (D13); broker data first; degrade to NEUTRAL (website scraping is already dropped, D15) |
| R17 **[0A]** | Silent behaviour changes in new major library versions (Polars 2.x row order, SQLAlchemy 2.1 greenlet extra, redis-py 8 RESP3 default, setup-uv tag removal) | Medium | High | Pinned lockfile; AGENTS.md invariants; explicit `maintain_order`/sort; CI on 3.13 + 3.14; upgrade only through PRs with full test gates |
| R18 **[0A]** | Library versions in the research report are wrong or don't exist | Medium | Low | `uv lock` is authoritative; deviations recorded in ADRs |
| R19 **[0A]** | Stale or quirky broker SDKs (smartapi 1.5.5, Kite on Twisted) | Medium | Medium | Thin native httpx/websockets adapters; SDKs isolated behind `BrokerGateway` |
| R20 **[0A]** | Host or AZ failure while positions are open | Low | Critical | Broker-side SL-limit placed on every fill; off-host dead-man's switch pages within 60 s; broker kill-switch runbook |
| R21 **[0B]** | NSE ToS breach / IP block from data collection | Medium | Medium | D15: website JSON API off by default; broker APIs first; polite access to published files only; no redistribution |
| R22 **[0B]** | Exchange timetable changes again (CAS v1 → v2 within 4 months) | High | High | All times from effective-dated rules; square-off derived from broker cutoffs; monthly circular review; flat-check alert |
| R23 **[0B]** | OTR / modification penalties via the broker | Low | Medium | OTR guard, no-op modification ban, candle-close trailing only, modification governor |
| R25 **[P1]** | OCI free-tier account issues: card verification fails, Mumbai A1 capacity unavailable, instance reclaimed, no SLA | Medium | High | PAYG upgrade (no reclamation) with ₹1 budget alert; rebuild script + reserved IP; fallback home PC + ISP static IP |
| R26 **[P1]** | Free LLM tiers change limits/models or disappear | High | Low | Three-provider chain + local Ollama; rules and vetoes don't depend on any LLM; nightly canary |
| R27 **[P1]** | Home PC unavailable before the open (power, sleep, updates) | Medium | Medium | Healthchecks alert by 08:15; runbook: rule-only/NEUTRAL scorecards or skip the day; intraday loop on OCI |
| R28 **[1A-bis]** | RSS buffers last only hours, so collector downtime loses filings (no compliant archive exists) | Medium | Medium | Always-on collector on OCI (5–10 min, 60–90 s in market); `collector_polls` gap detection → `calendar_state=UNKNOWN`; Upstox news (7 days) flags gap symbols |
| R29 **[P2]** | Screener factors have weak historical evidence (breakout effects not significant in the best academic study); funnel may starve (few candidates) | High | Medium | Pre-registered validation gates (Phase 2.5) before paper trading; accept small or empty lists rather than loosening thresholds; forward-test pre-open factors |
| R24 **[0B]** | Broker revokes static-IP API access (tech-savvy undertaking, rule tightening) or bans login automation | Low | High | Sign the undertaking; assisted-login path kept working; second broker adapter in the backlog |

---

## 22. Milestones & estimated schedule

Assumes one developer working with an AI coding assistant, roughly full-time. Add 50–100% for part-time.

| Week | Milestone | Gate |
|---|---|---|
| 0 | §3 verification register filled; decisions D1–D11 recorded | Verification log complete |
| 1–3 | **M0** Foundations (Phase 0, about 2 weeks after 0A's additions) | Phase 0 gate green (see the Phase 0 section) |
| 2–4 | **M1** Ingestion + RAG (Phase 1); history backfill started | Pre-market dry run on a live morning |
| 4–5 | **M2** Screener (Phase 2) | Funnel output reviewed against charts for 10 days |
| 5–8 | **M3** SMC engine (Phase 3) | Causality test plus visual QA on 20 days |
| 8–9 | **M4** Decision pipeline (Phase 4) | Phase 4 tests; latency benchmark |
| 9–12 | **M5** Risk + execution (Phase 5) with one broker adapter | Contract-note-exact costs; crash recovery test |
| 12–14 | **M6** Backtester + reconciliation (Phase 6) | Out-of-sample walk-forward report; **go/no-go on edge** |
| 14–15 | **M7** Paper + shadow build (Phase 7) | Paper running daily |
| 14–17 | **M8** Dashboard + Telegram + copilot (Phase 8), in parallel with paper running | Approval flow tested in paper |
| 16–17 | **M9** Production deploy + observability (Phase 9) | Runbooks rehearsed |
| 15–21 | Paper/shadow running window (4–6 weeks) | Phase 7 exit criteria |
| 21+ | **M10** Assisted-1 live | Phase 10 table |

**Critical-path note:** M6 is the real go/no-go. If out-of-sample E[R] after costs isn't clearly positive, go back to Phases 2–4 parameters and setup definitions **before** spending effort on Phases 8–10.

**Backlog (after go-live):** F&O / index options module. It must encode the research's derivative rules, each verified first: ₹15 lakh minimum contract size, Nifty 65 / Bank Nifty 30 lots, Nifty-only Tuesday weekly expiry, upfront option-buyer premium, no calendar-spread margin benefit on expiry day, extra 2% ELM on short index options on expiry day, plus option-chain features. Also: second execution broker for failover; options-based hedging; multi-account support (requires a regulatory review first).

---

## 23. Appendices

### A. Constants (initial values from the research; **all subject to §3 verification**)

| Key | Value |
|---|---|
| ops_cap_per_segment | 8.0 orders/s (regulatory line: 10) |
| mods_per_order_cap | 20 (Zerodha limit 25) |
| mods_per_hour_cap | 800 (Angel limit 1,000) |
| trail_min_advance | 0.5 × ATR14, closed bars only |
| stop_floor_pct | 0.50% |
| friction_warn_R / reject_R | 0.18R / 0.20R |
| slippage_per_leg | 0.025% |
| risk_per_trade | 0.75% (start live at 0.25%) |
| max_heat | 2.25R, ≤ 3 positions, ≤ 1 per sector |
| daily_kill | −2.5R or −2.0% equity, or 3 consecutive full stops |
| confluence_gate | ≥ 70 / 100 |
| llm_inline_timeout | 750 ms (fallback path only) |
| screener: ATR% floor / price floor / liquidity | ≥ 1.80% / ≥ ₹100 / median value ≥ ₹50 Cr and depth slippage ≤ 0.15% |
| CPR / compression | CPR = rank-only (weight 0.05); compression `NR7 ∧ (range ≤ 0.70×ATR20 ∨ BB-bw pct ≤ 0.25)` = rank factor 0.15 (Phase 2, C5) |
| gap band (Stage A) | 0.75% ≤ \|gap\| ≤ 2.50% + sector agreement; \|gap\| > 2.50% excluded (≥ 3.0% hard veto) |
| RVOL Stage B / sweep | ≥ 1.8 (cumulative 09:15–09:20 vs 20-day median, auction haircut 0.90) / ≥ 1.5 |
| Stage B | first-candle range/ATR14 0.25–0.50; CLV_5m ≥ 0.70 / ≤ 0.30 + VWAP side; target 6–8 |
| swing order k | 3 (5m/15m), 2 (1m) |
| displacement body ratio | ≥ 0.55 |
| FVG thresholds | mid-bar body > 0.7·ATR, gap ≥ 0.15·ATR |
| OB stop buffer | 0.15·ATR below/above distal |
| EQH/EQL tolerance | 0.08% |
| Initial Balance | 09:15–09:45 |
| Cash session (CAS v2, from 2026-12-07) | pre-open 09:00–09:12 (random close 09:08–09:10); CTS 09:15–15:30 for **all** cash stocks; closing auction 15:30–15:40 (F&O stocks) |
| System cutoffs (computed, provisional) | entry cutoff = broker MIS cutoff − 35 min (≈ 14:45); square-off = cutoff − 15 → −10 min (≈ 15:05–15:10); assert flat = cutoff − 5 min |
| CAS v1 (backtests 2026-08-03 → 2026-12-06) | F&O cash stocks CTS end 15:15; entries blocked 14:30; square-off 15:00–15:02 |
| F&O | close 15:45 (expiring index 15:30 on expiry day) from 2026-12-07; 15:40 under CAS v1 |
| Lot sizes (fallback) | NIFTY 65, BANKNIFTY 30, FINNIFTY 60, MIDCPNIFTY 120, NIFTYNXT50 25 |
| Tick sizes | instrument master first; fallback bands < ₹250 0.01 / ≤ ₹1,000 0.05 / ≤ ₹5,000 0.10 / ≤ ₹10,000 0.50 / ≤ ₹20,000 1.00 / above 5.00 |
| Intraday equity costs (verified) | STT 0.025% sell; exchange 0.00307% each side; SEBI 0.0001%; stamp 0.003% buy; GST 18% on brokerage + exchange + SEBI (+ IPFT/clearing) |
| OTR guard | warn at 20, block symbol at 40 (exchange fees start at 50) |

### B. Friction math (from research §1.3)

- Notional `N = 1R / d_stop`
- Total friction `F = C_statutory(N) + S_slippage(N)`
- Effective R:R `= (R_target − F/1R) / (1 + F/1R)`
- Breakeven win rate `= (1 + F/1R) / (R_target + 1)`
- Worked example from the research: E = ₹5,00,000, 1R = ₹5,000, d_stop = 0.20%, so N = ₹25 L, statutory ≈ ₹934 and slippage ≈ ₹1,250, giving F ≈ ₹2,184 (0.44R) and a breakeven win rate ≈ 47.9% at 2:1. At d_stop ≥ 0.50%, F ≤ about 0.18R. **V10–V12 are now confirmed by 0B, so this example becomes a Phase 5 unit test.** 0B also confirmed the Zerodha calculator example: buy 1,000 @ ₹400, sell @ ₹440 → ₹200.62 total.

### C. NSE data sources (updated by 0B: V31–V33)

**Compliant / preferred** (Tier 2 in Phase 1.2; personal use, polite rates, no redistribution):

| Purpose | URL |
|---|---|
| Corporate announcements (RSS) | `https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml` |
| Corporate actions (RSS) | `https://nsearchives.nseindia.com/content/RSS/Corporate_action.xml` |
| Equity master | `https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv` |
| Price bands (non-F&O fixed bands) | `https://nsearchives.nseindia.com/content/equities/sec_list.csv` |
| F&O lot sizes / underlyings | `https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv` |
| F&O contract master (tick, lot) | `NSE_FO_contract_{ddmmyyyy}.csv.gz` (nsearchives) |
| F&O ban list | `fo_secban_{ddmmyyyy}.csv` (nsearchives) |
| Participant-wise OI | `fao_participant_oi_{ddmmyyyy}.csv` (nsearchives) |
| EOD bhavcopy | CM-UDiFF common bhavcopy (nsearchives, since 2024-07-08) |
| Index constituents | `niftyindices.com/IndexConstituent/ind_nifty50list.csv` and sectoral lists |
| Board meetings (RSS) | NSE `…/content/RSS/Board_Meetings.xml`; BSE `https://beta.bseindia.com/Data/XML/BoardMeetingsFeed.xml` |
| Financial results (RSS) | NSE `…/content/RSS/Financial_Results.xml`; BSE `https://www.bseindia.com/Data/XML/FinancialResultsFeed.aspx` |
| BSE announcements / corporate actions (RSS) | `https://www.bseindia.com/data/xml/announcements.xml`; `https://www.bseindia.com/data/XML/CorpActionFeed.aspx` (BSE's RSS page explicitly allows automated feed readers) |
| **Upstox (data broker, ₹0)** | Full Quotes V3 `GET /v3/market-quote/quotes` (pre-open IEP/IEQ); WS Market Data Feed V3; FII/DII `GET /v2/market/fii`, `/v2/market/dii`; news `GET /v2/news` (7 days); fundamentals + corporate actions `GET /v2/fundamentals/{isin}/…` |

**Website JSON API: Terms of Use prohibit automated access. Not built (D15 = a).** Listed for reference only:

| Purpose | URL | Status (0B) |
|---|---|---|
| Pre-open F&O | `/api/market-data-pre-open?key=FO` | Live; ToS-restricted. Use broker pre-open quotes instead |
| Quotes / option chain | `/api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolData` / `getSymbolDerivativesData` / `getOptionChainData` | Live; ToS-restricted |
| Holidays | `/api/holiday-master?type=trading` | Live; ToS-restricted. Use the NSE circular + overrides file |
| Retired | `/api/equity-stockIndices?index=SECURITIES IN F%26O`, `/api/quote-equity` | Retired |

**`api.bseindia.com` is also prohibited** by BSE's website policy ("You should not conduct any systematic or automated data collection activities…"); only BSE's RSS feeds are used.

**Official licensed feeds (NSE Data & Analytics, per year, excl. GST):** EOD ₹1,00,000; real-time non-display L1 ₹23,90,000; tick-by-tick ₹51,90,000; corporate data ₹10,60,000. Out of scope under the zero-budget rule.

### D. Broker capability matrix (verified by 0B, Nov 2026)

| | Zerodha Kite | DhanHQ v2.6 | FYERS v3 | Angel One SmartAPI | Upstox v2/v3 |
|---|---|---|---|---|---|
| **API cost** | Personal ₹0 (no data/WS); Connect **₹500/mo** | Trading ₹0; **Data ₹499+GST / 30 days** | Standard ₹0; Prime ₹499/mo | **₹0 incl. WS + historical** | **₹0 all APIs** |
| Intraday brokerage | min(0.03%, ₹20) | min(0.03%, ₹20) | min(0.03%, ₹20) | ≤ ₹20 (confirm live tariff) | ≤ ₹20; **₹10/order API promo until 2026-12-31** |
| Order limits | 10/s, 200/min, 5,000/day (incl. rejects); **25 mods/order** | 10/s, 7,000/day | 10/s, 200/min; **> 3 minute-breaches → day block** | **9/s combined**, 500/min, **1,000/hr** per endpoint | 10/s, 500/min, 2,000/30 min |
| Market orders via API | Only with `market_protection` ≠ 0 | Auto-converted to MPP limit | Auto-converted to MPP limit | **Banned (also IOC)** | Only with `market_protection` −1 or 1–25 |
| WebSocket | 3 conns × 3,000 instr., 5-depth | 5 conns × 5,000; 20-depth (50 instr.), 200-depth (1) | 100 symbols (Std) / 5,000 (Prime) | 3 conns × 1,000 tokens, 5-depth | 2 conns (Normal) / 5 (Plus); 5-depth (30 on Plus) |
| Historical 1m | 60 days/request | 5 years intraday | 1 year (Std) | 30 days/request | 1 month/request |
| Login automation (ToS) | ❌ Prohibited | ✅ Official TOTP endpoint | ❌ Daily OAuth+2FA | ✅ Official TOTP endpoint | ❌ Manual approval |
| Token expiry (IST) | 06:00 | 24 h | 06:30 | 00:00 | 03:30 |
| Kill-switch API | ❌ (web console only) | ✅ `/v2/killswitch`, P&L exit | ✅ `/api/v3/killswitch/activate` | ❌ | ✅ `/v2/user/kill-switch` (12 h cooldown) |
| Static IP | IPv4+v6; cloud OK | IPv4; 7-day change limit | Cloud OK | **IPv4 only**; cloud OK | IPv4+v6; IP change invalidates tokens |
| MIS auto-square-off (CAS v1) / fee | 15:12 CAS, 15:25 non-CAS / ₹59 | 15:10 / ₹23.60 | 15:05, 15:20 / ₹59 | 15:10 / **₹0** | 15:10, 15:25 / ₹88.50 |
| SDK | kiteconnect 5.2.2 (Twisted WS) | dhanhq 2.3.0 | fyers-apiv3 3.3.0 | smartapi-python 1.5.5 (stale; use raw HTTP) | upstox-python-sdk 2.31.0 |

**Zero-budget shortlist (provisional; chunk 1F confirms):**
- **Angel One:** everything free, official TOTP login, ₹0 auto-square-off penalty. Downsides: no kill-switch API, 9 OPS, 1,000 modifications/hr, stale SDK.
- **Upstox:** everything free, kill-switch API. Downsides: manual morning login approval, and the ₹10 promo ends on 31 Dec 2026.
- **Dhan:** free order API, TOTP login, kill-switch API, best depth. Downside: market data costs ₹499 per 30 days, so pair it with free data from Angel or Upstox.

### E. How to use this plan with an AI coding assistant (from research §4, adapted)

1. Put the §2 laws and domain invariants in **`AGENTS.md`** (≤ 150 lines), with numbers referenced from `config/market_rules.yaml`. Keep `CLAUDE.md` as a thin `@AGENTS.md` import. Enforce the hard rules with code (ruff, mypy, import-linter, AST guard, `.claude/settings.json` hooks), not prose alone.
2. Use **one fresh session per phase**. Give it this plan's phase section plus the public interfaces from earlier phases (`schemas.py`, `settings.py`, the ABCs), not the whole history.
3. Ask it to write the tests first from the phase's test list, then the implementation. Don't move on until the phase gate is green.
4. Keep the execution node (static IP) separate from development. Phases 1–4 and 6 never need the whitelisted IP.
5. Don't put real capital on until Phase 7's exit criteria and Phase 10's Assisted-1 entry criteria are met.

### F. Phase 0A research outcomes (received 2026-11-28)

**Source:** Gemini report "TradeAssist Phase 0 Platform Engineering and SRE Research Blueprint (Late November 2026)", answering prompt 0A in `docs/research-prompts/phase-0-foundations.md`. The full report is saved at [`docs/research-reports/phase-0A.md`](research-reports/phase-0A.md). Its draft code (pyproject, market_rules loader, Clock, audit DDL, logging, Dockerfile, compose, CI, AST guard, CLAUDE.md) is the starting point for Phase 0, with the fixes listed below.

**Decision register** (becomes ADR-001…014):

| ADR | Domain | Decision | Rejected |
|---|---|---|---|
| 001 | Runtime | CPython 3.14 (GIL build); CI 3.13 + 3.14 | 3.12 (security-only), 3.15 (too new), 3.14t free-threaded |
| 002 | Packaging & tasks | uv 0.13.10 (PEP 735 groups) + just | Poetry, PDM, make, nox, poe |
| 003 | Lint / types / architecture | ruff + mypy --strict (pydantic plugin) + import-linter + custom AST guard | ty (beta), basedpyright (no pydantic plugin), PyTestArch |
| 004 | Config & rules | pydantic-settings + ruamel.yaml (YAML 1.2), effective-dated contiguous `market_rules.yaml` | PyYAML (YAML 1.1 time bug), strictyaml (stale) |
| 005 | Money | Integer paise; Decimal only for fees/tax; float only in indicators | float in OMS, Decimal everywhere |
| 006 | Time & calendar | Injectable Clock + custom AsyncScheduler + zoneinfo + pandas_market_calendars (NSE) + overrides + NSE reconciliation + chrony | APScheduler, exchange_calendars (no XNSE), pendulum/whenever |
| 007 | Instruments | Canonical `(isin, exchange, segment)` model, daily 08:00 refresh with invariant gate; FYERS + Dhan + NSE files | broker-token keys, Kite-only master |
| 008 | Databases | PG 18.7 self-managed on exec node (OLTP); separate PG 18.7 + pgvector 0.8.7 `halfvec(1024)` HNSW on research node; SQLAlchemy 2.1 + asyncpg; Alembic | PG 19.0 (too new), TimescaleDB, psycopg3, RDS Multi-AZ | *(superseded in part: Appendix H)*
| 009 | Audit & lake | SHA-256 hash-chained `audit.event_log` → daily Parquet to S3 Object Lock (5 years); ZSTD Parquet + DuckDB + Polars lake | unhashed logs, ArcticDB, ClickHouse/QuestDB | *(superseded in part: Appendix H)*
| 010 | State, bus, serde | Valkey 8.1.12 + Valkey Streams + in-process priority TypedEventBus; msgspec / orjson / pydantic | Redis 8 (licence), Dragonfly, ElastiCache, NATS, ZeroMQ |
| 011 | Resilience | Tri-layer halt latch; systemd-bounded restarts; stdlib asyncio (no uvloop by default) | `restart: always`, supervisord, default uvloop |
| 012 | Observability | structlog + prometheus-client; off-host Prometheus/Alertmanager → Telegram; Grafana Cloud free dead-man's switch; Sentry Cloud free | OpenTelemetry tracing, self-hosted Sentry |
| 013 | Security & CI/CD | SSM SecureString → memory/tmpfs; AES-GCM tokens with AAD; SSM Session Manager; two-target Dockerfile; SHA-pinned CI with market-hours freeze | `.env` on disk, Secrets Manager, SSH, Alpine, floating action tags | *(superseded in part: Appendix H)*
| 014 | Engine architecture | Custom hexagonal asyncio engine borrowing NautilusTrader patterns (Clock, fixed-point prices, priority dispatch, startup reconciliation) and freqtrade's dry-run/Telegram UX; native async broker adapters | Embedding NautilusTrader (v2 RC churn, no Indian adapters), OpenAlgo on the hot path (AGPL, extra HTTP hop), backtrader/zipline/LEAN |

**How this changed earlier decisions:**
- **D9:** one Postgres becomes **two Postgres instances** (OLTP on exec, pgvector on research).
- **D6:** the execution node was **t4g.large** (since superseded by OCI Always Free; see Appendix H); research-node hosting was open (**D13**, since resolved).
- **§6:** Redis → **Valkey**; APScheduler → **custom scheduler**; uvloop → **off**; Fernet → **AES-GCM**; Python 3.12 → **3.14**; flat layout → **hexagonal** (§7).
- **Phase 0:** grows to about 2 weeks and takes on the broker gateway protocol, the instrument-master parsers and a minimal paper gateway.
- **§20:** coverage thresholds rise (95/85/80).
- **Appendix E:** CLAUDE.md becomes AGENTS.md + a thin CLAUDE.md.

**Review notes: where the 0A output needs correcting or checking before use**
1. **Version pins are the report's claims.** `uv lock` decides the real versions. In particular, check `anthropic==2.14.0`, the PG 19 release-date claim (irrelevant since PG 18 is chosen), and tool versions such as `just`/`pyrefly`.
2. **`SimClock.advance_to`** yields only once per wake-up. Replace that with a drain-until-quiescent loop (Phase 0.5).
3. **`RealClock.now_utc`** uses float division of nanoseconds and loses precision. Use integer arithmetic.
4. **Audit DDL** grants and revokes on `tradeassist_app` before creating it. Create the roles in the migration first.
5. **`market_rules.yaml` schema** merges the system square-off with broker auto-square-off times and has no entry-block times or F&O costs. Extend it (Phase 0.3).
6. **CAS square-off of 15:04** leaves 1 minute before Groww's 15:05. Keep the plan's 15:00–15:02 window with 15:04 as the hard deadline.
7. **CI deploy freeze** uses `grep $TODAY` on the overrides file, which also matches closure dates. Use the calendar module.
8. **Regulatory statements inside 0A** (CAS timings, tick bands NSE/CMTR/67133, fee rates, broker square-off times, SEBI circulars) are **not** the source of truth. 0B's verified values override them.
9. **Graviton (ARM) execution host:** confirm aarch64 wheels for every execution dependency, or fall back to t3.large (x86).
10. **pymupdf is AGPL** and `OpenAlgo` is AGPL. Both are fine for private research use. Never put them in a distributed build.

**New open questions from 0A** (added to §4):
- **D13 Research-node hosting:** AWS (simple, but NSE/Akamai may block it) or a non-AWS Indian VPS / home machine with clean egress for scraping.
- **D14 Morning login automation:** which brokers allow TOTP automation (Dhan and Angel expose TOTP token APIs; Kite and Upstox need browser OAuth). Confirm with your broker's compliance desk. 0B also covers this.
- **D1 (sharpened):** benchmark the shortlisted brokers from the execution node before committing; prefer raw httpx/WS over the vendor SDKs' synchronous internals.


### G. Phase 0B research outcomes (received 2026-11-28)

**Source:** Gemini report "Primary-Source Verification of Indian Capital-Markets Compliance, Microstructure, Transaction Costs, Broker APIs, and Taxation (V01–V35)", saved at [`docs/research-reports/phase-0B.md`](research-reports/phase-0B.md). It includes a full machine-readable YAML, which becomes the **data source** for `config/market_rules.yaml` and `config/broker_limits.yaml`. The schema still follows Phase 0.3: effective-dated, contiguous versions.

**What changed in the plan:**

| Area | Change |
|---|---|
| §3 register | All 21 original claims resolved; V13 (tick size) corrected; V06/V08 superseded by CAS v2; V17 ToS problem; V20 broker split |
| §8 timeline | Rewritten for CAS v2 (2026-12-07): 15:30 close for all cash stocks; pre-open until 09:12; Stage A at 09:12:30; square-off derived from the broker cutoff |
| Phase 0.3 | Rule-version list expanded (below) |
| Phase 0.6 | NSE holiday API (ToS-restricted) replaced by the published circular + overrides file + broker holiday data |
| Phase 1.2 | NSE website scraping dropped by default; broker APIs + official RSS/archive files first (D15) |
| Phase 2.3 | Stage A moved to 09:12:30 |
| Phase 4 | `REJECT_CAS_WINDOW` → `REJECT_ENTRY_CUTOFF` (computed from the broker cutoff) |
| Phase 5 | Per-broker order-type rules; OTR monitor; ban on no-op modifications; login mode per broker; EOD scheduler rewritten (5.6) |
| Phase 6 | Tax-ledger export using Income-tax Act 2025 rules |
| Phase 10 | Tech-savvy undertaking added to the compliance checklist |
| Decisions | D1/D2/D14 updated; **D15** (data-sourcing policy) added |
| Appendices | A (constants), C (data sources), D (broker matrix) rewritten |

**Rule versions for `market_rules.yaml`** (backtests reach back to 2024):

| `effective_from` | What changes | 0B refs |
|---|---|---|
| 2024-01-01 | Baseline: tick 0.05; pre-open 09:00–09:08; cash close 15:30; STT futures 0.0125%, options 0.0625%; exchange charges slab-based (**approximate**, backtests only) | V19, V20 |
| 2024-10-01 | True-to-label flat exchange charges (cash 0.00307% incl. IPFT); STT futures 0.02%, options 0.10% | V19, V20 |
| 2024-11-20 | Index derivatives: ₹15 lakh minimum contract, one weekly expiry, +2% expiry-day ELM (F&O only) | V16–V18 |
| 2025-04-15 | Price-band tick sizes (6 bands) | V27 |
| 2025-09-01 | NSE expiries move to Tuesday | V17 |
| 2025-12-06 | Pre-open extended to current-month futures | V13 |
| 2026-01 series | Index lot sizes NIFTY 65, BANKNIFTY 30, FINNIFTY 60, MIDCPNIFTY 120 | V15 |
| 2026-03-01 | Exchange charge split into transaction + IPFT ₹0.01/crore (totals unchanged) | V20 |
| 2026-04-01 | STT futures 0.05%, options 0.15%, exercise 0.15%; SEBI algo framework mandatory | V01, V19 |
| 2026-08-03 | CAS v1: F&O cash stocks stop at 15:15, auction 15:15–15:35; F&O close 15:40 | V10, V12 |
| 2026-09-07 | Pre-open v2: 09:00–09:05 / 09:05–09:10 (random close 09:08–09:10) / matching 09:10–09:12 | V13 |
| 2026-12-07 | **CAS v2:** cash close 15:30 for all; auction 15:30–15:40; F&O 15:45 (expiring index 15:30) | V10–V12 |

**Review notes (where to stay careful):**
1. **Broker data partly secondary.** Several values for Angel One, Dhan and Upstox come from third-party audits (Indfolio, OneTradeJournal, KnowYourBrokerage) rather than primary broker pages. Re-check them on the chosen broker's live documentation when building its adapter.
2. **Post-7-Dec MIS cutoffs are unknown.** Keep placeholders until brokers publish.
3. **Tier 2 NSE files are a grey zone.** Whether the website ToS covers `nsearchives` files and RSS isn't settled. That risk is yours to accept (D15).
4. **Login automation isn't settled long-term.** Dhan and Angel support it officially today, but 0B flags that exchanges could later enforce SEBI's "OAuth only" wording. Keep the assisted-login path working for every broker.
5. **2027 holidays aren't published.** The 2027 calendar must not be marked trusted until NSE's circular (expected mid-December 2026) is loaded into the overrides file.
6. **Stock-option tick sizes are unresolved** (0.01 vs 0.05 below ₹250). Not relevant until F&O; always use the contract master.


### H. Phase 1 research outcomes (received 2026-11-28)

**Source:** compiled report of chunks 1A–1F, saved at [`docs/research-reports/phase-1/phase-1-compiled.md`](research-reports/phase-1/phase-1-compiled.md) ("R1"). **Caveat:** chunks 1A/1B used the pre-compliance prompt wording, so R1's data-acquisition design assumes NSE website scraping. R1's sources section was condensed when saving; the full list is in the original paste.

**Adopted as-is:**
- the permissive document stack (pypdfium2 / pdfplumber / docling / rapidocr / tesseract);
- bge-base 768-dim via fastembed;
- Postgres FTS + RRF;
- B-tree exact vector search;
- the three-tier scoring funnel;
- the prompt, schema and guardrails;
- the Tier 0 category/veto table;
- the asyncio DAG and concurrency caps;
- the resilience stack (aiolimiter / tenacity / purgatory / hishel);
- the storage DDL;
- the testing and evaluation plan;
- the free observability stack;
- OCI + home-PC hosting, sops+age, OCI WORM audit, and R2/B2 backups.

**Adopted with changes:**

| R1 item | Change | Why |
|---|---|---|
| P1-01 `curl_cffi` impersonation client | **Removed** (after 1A-bis) | NSE ToS (0B V32), D15 = a |
| P1-04/05/07 website-API sources (announcements JSON, event calendar, FII cash, pre-open, XBRL, PIT, holidays) | **Not built**; replaced by compliant sources (1A-bis): defaults = RSS, nsearchives files, broker pre-open, a **derived results calendar** | Same |
| P1-09 FII regime | **OI-only mode** when no compliant cash source; thresholds limited to half weight until back-tested | Cash source is website-only; thresholds UNVERIFIED |
| Stage 5 intraday polling on the home PC | RSS polling, so it **can run on OCI** | Removes the "PC awake all day" requirement (R1 conflict #10) |
| P1-16 LLM backends | Groq → Gemini → Ollama as R1, **plus an optional Claude Haiku 5.5 backend (≈ ₹14/mo), off** | Keeps a quality upgrade path if the budget ever allows |
| BSE API backup | **Dropped**; BSE official RSS used instead | BSE website policy prohibits automated collection (1A-bis) |

**What changed elsewhere in the plan:**
- **Infrastructure:** §5.2 topology, §6 (hosting, vector store, PDF, embeddings, LLM, secrets, host security, observability rows), Phase 0.2/0.8/0.12/0.13, Phase 9 rewritten for OCI + home PC.
- **Decisions:**
  - D6 (OCI) and D13 (home PC) resolved;
  - D7 (free LLM tiers), D8 (bge-base) and D9 (halfvec(768), no HNSW) updated;
  - D1/D2 shortlist gains Shoonya.
- **ADR updates** (Appendix F rows superseded):
  - ADR-008: research DB `halfvec(768)` + B-tree;
  - ADR-009: audit archive on **OCI Object Storage retention lock** instead of S3 Object Lock;
  - ADR-013: **sops+age** instead of AWS SSM, SSH-over-Tailscale deploys instead of SSM.

**Review notes (things R1 got wrong or left risky):**
1. R1 presents scraping from a residential IP as a feature ("residential IP bypasses NSE's Akamai datacenter blocks"). That is exactly what the ToS forbids. It's excluded from the default.
2. The "results today" veto depended on the website's event calendar. The **derived calendar** from board-meeting intimations is untested; validate it against a month of history before trusting it as the only source.
3. Several model IDs (`qwen3.8-27b`, `gemini-3.5-flash-lite`) and free-tier limits are unverified, and those tiers change often. Keep IDs in config, run the nightly canary, and fall back to Ollama.
4. **Gemini's free tier may use prompts for training.** Fine for public filings; never send positions, P&L or account data to any free LLM tier.
5. OCI free tier has real operational risk (card verification, capacity, reclamation, no SLA). Covered by R25 and a rebuild runbook.
6. **Shoonya and Flattrade weren't in the 0B verification** (static-IP rules, login automation, kill switch, MIS cutoffs). Verify them the same way before choosing them in D1.
7. `rapidocr`, `ranx` and other Python 3.14 wheels are unverified. Check during Phase 0's dependency lock.


**Addendum: research chunk 1A-bis (received 2026-11-28).** Saved at [`docs/research-reports/phase-1/1A-bis.md`](research-reports/phase-1/1A-bis.md).

- **Settles D15 = (a).** Compliant ₹0 sources exist for the results calendar (NSE + BSE board-meeting RSS), FII/DII cash (Upstox API, history from 2026-04-01) and pre-open IEP (Upstox V3, fields added 2026-09-04).
- **BSE's `api.bseindia.com` is prohibited**, like NSE's website API.
- **No compliant announcement archive exists.** That's why the always-on collector (Phase 1.2) and the calendar-uncertainty rule (Phase 1.5) were added.
- **No compliant XBRL index exists.** Results filings are treated as volatility vetoes instead of being parsed.
- **Review notes:**
  1. Most Upstox field names come from its docs; several (`total_sell_quantity` in pre-open, Analytics Token coverage beyond FII/DII) are UNVERIFIED, so live-test them on setup day.
  2. The NSE RSS terms clause wasn't found. BSE explicitly allows feed readers; NSE's RSS is treated as acceptable personal use at polite rates.
  3. The NSDL FPI portal isn't automated, because its terms are unclear.

### I. Phase 2 research outcomes (received 2026-11-28)

**Source:** compiled report of chunks 2A–2D, saved at [`docs/research-reports/phase-2/phase-2-compiled.md`](research-reports/phase-2/phase-2-compiled.md) ("R2"). Chunk 2D was truncated after Q6; its protocol content was usable.

**Adopted:**
- Upstox V3 history (+ FYERS/Angel backups, bhavcopy cross-check);
- local corporate-action back-adjustment;
- a point-in-time F&O universe keyed by ISIN;
- the Hive Parquet lake + DuckDB idempotent merge + data-quality checks;
- **narrow CPR demoted from a gate to a minor rank factor**;
- gap band **0.75–2.50%** with sector agreement and ≥ 3% exclusion;
- time-of-day cumulative RVOL ≥ 1.8 with an auction haircut;
- ORRS, sector breadth, India-VIX regime;
- **Stage B target 6–8, accepting fewer**;
- rank-based composite;
- numba exact Wilder ATR;
- Polars row-order discipline;
- the full validation protocol (pre-registration, block bootstrap, walk-forward, single holdout, DSR/SPA).

**Corrections to R2:**

| # | R2 item | Problem | Plan decision |
|---|---|---|---|
| C1 | Stage B "close at 09:20 beyond the 09:15–09:19 opening range" (R2's own fix of 2B) | Still impossible: the 09:20 close is the close of the 09:19 bar, which can't exceed that bar's high | Stage B uses **first-candle direction** (CLV_5m ≥ 0.70 / ≤ 0.30 + VWAP side); the ORB break becomes a Phase 3/4 entry event |
| C2 | Index regime "NIFTY 20-day VWAP" | An index has no traded volume, so VWAP is undefined | NIFTY vs its **20-day SMA** (or near-month futures VWAP later) |
| C3 | Results day allowed "if neutral + sector-driven" | Conflicts with Phase 1 hard veto 2 | Keep the **hard exclusion** |
| C4 | "Within 2% of circuit band" | F&O stocks have dynamic operating bands (0B V28) | Use the broker quote's current band edges |
| C5 | Compression (NR7 ∧ …) as a hard Stage A filter | NR7 fires on roughly 1 day in 7, so chained with the gap band + sector agreement, Stage A would often yield ≈ 5, not 25 | **Rank factor (0.15)**; the hard-filter variant is pre-registered for validation |
| C6 | POIR needs buy/sell quantity at equilibrium | Upstox exposes IEQ and imbalance totals; side availability unverified | Defined fallback variant; NaN if neither works |
| C7 | IEQ snapshot at 09:07:30–09:08 | That's the pre-Sep-2026 timetable | Snapshot at WS `PRE_OPEN_END` (≈ 09:10–09:12) + 09:05 |
| C8 | polars 2.0.0 / DuckDB 1.x pins | Conflict with Phase 0 (polars 2.2, DuckDB 2.0) | Phase 0 lockfile wins |

**Residual risks:**
- Gap and RVOL thresholds rest mostly on practitioner evidence (the strongest academic source, Wang & Gangwar, found intraday breakout effects **not significant**, p ≈ 0.45–0.50). That's exactly why the validation gates must pass before Phase 7 paper trading relies on the funnel.
- Pre-open factors can only be validated forward.

---

*This plan is engineering guidance, not investment advice. Most retail intraday strategies don't survive costs. The backtest and paper gates exist to find that out cheaply.*
