# Verification log

Every regulated or broker-specific value the code relies on, with its source. Copied from plan §3 (Phase 0B report, 2026-11-28) at Phase 0.17. **The code reads values only from `config/market_rules.yaml`, `config/broker_limits.yaml` and `config/nse_calendar_overrides.yaml`.** This log records why each value is what it is.

When you re-verify something, add a row to the change log at the bottom with the date, the item, the result and the source. Never rewrite history rows.

## Where each item lives in the code

| Items | File |
|---|---|
| V04 (OPS), V05 (no MARKET), V06/V08 (CAS v1/v2, F&O close), V10–V13 (STT, exchange, stamp, ticks) | `config/market_rules.yaml` (7 effective-dated versions) |
| V07 (MIS cutoffs), V14 (rate/modification limits), V18, V20 (login automation), kill-switch APIs, static-IP rules | `config/broker_limits.yaml` |
| Holidays, special sessions (2024–2027) | `config/nse_calendar_overrides.yaml` (2027 provisional) |
| V13 instrument ticks, V16 CAS eligibility, price bands | daily instrument master (`infrastructure/instruments/`) |
| V17 / V32 data-source terms | `AGENTS.md` (never scrape `www.nseindia.com` / `api.bseindia.com`) |

## Register (from 0B)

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

## Re-check schedule
- **Early December 2026:** each broker's post-CAS-v2 MIS cutoff times (V07), and the NSE 2027 holiday circular.
- **January 2027:** Upstox brokerage after the promo ends.
- **Monthly:** exchange-circular review (CAS scope, tick bands, fees).
- **Quarterly:** full re-verification of V04–V11 and V14.

## Open items (block the dependent feature until resolved)

- **Post-CAS-v2 MIS cutoffs** for every broker (V07): `mis_cutoffs_confirmed_for_cas_v2: false` in `broker_limits.yaml` until each broker publishes them.
- **NSE 2027 holiday circular:** 2027 stays `confirmed: false`, which blocks live trading for every 2027 date.
- **2025 ad-hoc closures / DR sessions** not exhaustively audited (D01 caveat).
- **Shoonya and Flattrade** were not part of 0B; verify them the same way before choosing either in D1.

## Change log

| Date | Item | Result | Source |
|---|---|---|---|
| 2026-11-28 | V01–V21 + new facts | Entered from the Phase 0B report | `docs/research-reports/phase-0B.md` |
| 2026-11-28 | 2024/2025 holidays and special sessions | Entered | NSE circulars via D01 (`docs/delegation/D01-result.md`) |
| 2026-11-28 | Instrument-master file formats (Upstox, FYERS, Dhan, NSE fo_mktlots/sec_list) | Checked against real downloads; golden samples in `tests/golden/instruments/` | Phase 0.7 |
| 2026-11-28 | NSE/BSE RSS formats and buffer sizes (Phase 1.8 open item) | NSE announcements 240 items (~15 h, Saturday); NSE board meetings 3; NSE corporate actions 5; NSE financial results 3; BSE announcements 644–649; BSE board meetings 7 (today's meetings only); BSE corporate actions 33. NSE items have no symbol (company legal name only) | live fetch; golden copies in `tests/golden/feeds/` |
| 2026-11-28 | NSE `fo_secban.csv` and `fao_participant_oi_DDMMYYYY.csv` formats | Ban list header carries the trade date; participant-OI title row is double-quoted and splits the date across CSV cells | live fetch; `tests/golden/nse_files/` |
| 2026-11-28 | Python 3.14 wheels (Phase 1.8 item 3) | pypdfium2 5.15.2, pdfplumber 0.11.11, rapidocr 3.10.0 (models bundled), onnxruntime 1.32.0, fastembed 0.9.1 all install and run on macOS arm64 / CPython 3.14 | `uv add --group research` + live runs |
| 2026-11-28 | Real filing PDFs (14 from today's NSE feed) | Most are digital text; a scrutinizer report is a pure scan; **KHFM's results filing has text only on page 1, tables scanned**. RapidOCR ≈ 3.4 s/page at 300 DPI | `tests/golden/pdfs/` |
| 2026-11-28 | Local Ollama structured output | `llama3.2` returned schema-valid JSON for 3 test filings (CEO resignation → TOXIC_NO_TRADE, ₹450 cr order → STRONG_BULLISH, analyst meet → NEUTRAL) in 1.7–9.9 s, ₹0 | live smoke |
| 2026-11-28 | Upstox FII/DII cash (Analytics Token) | ✅ Works. **Corrected 1A-bis:** `buy_amount`/`sell_amount` are already **₹ crore**, not INR (27-Nov FII +1,634.33 cr, DII −556.42 cr); 30 days per call | `tests/golden/upstox/` (captured) |
| 2026-11-28 | Upstox quotes V3 (Analytics Token, closed market) | ✅ Works. Fields: `prev_close_price`, `total_buy_quantity`, `total_sell_quantity`, `indicative_equilibrium_price/quantity`, `indicative_imbalance_quantity_*`, `reference_price`, `cas_eligible`. Outside pre-open IEP is **0, not null** → treated as no data. Live pre-open values still to capture on a trading morning (D03) | `tests/golden/upstox/` |
| 2026-11-28 | LLM free tiers, live | ✅ Groq `openai/gpt-oss-120b` (1.1–1.6 s) and Gemini `gemini-3.5-flash-lite` (1.1–1.3 s) both schema-valid and correct on 3 test filings. **`gemini-2.5-flash-lite` is listed but closed to new users (HTTP 404)** | live, `just check-keys` |
| 2026-11-28 | Upstox History V3 (Phase 2.1) | ✅ 1-minute bars back to 2022-01, newest first, `ts` = IST bar start, **~1 month per 1-minute request** (longer → UDAPI1148), years per daily request; split/bonus adjusted (RELIANCE 2022 on the post-bonus scale); Muhurat bars included; index bars have volume 0 | live; `tests/golden/upstox/history_*.json` |
| 2026-11-28 | NSE UDiFF bhavcopy + index constituent files | ✅ `nsearchives` `content/cm/BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv.zip` matches Upstox exactly (RELIANCE 27-Nov close 1,382.60, volume 12,173,225); 15 of 16 sectoral `ind_<slug>list.csv` exist (no Private Bank) | live; `tests/golden/nse_files/` |
| 2026-11-28 | Upstox index keys (Phase 2.7) | ✅ `NSE_INDEX|Nifty 50`, `NSE_INDEX|India VIX` and 13 sector keys; **no key for Nifty Consumer Durables** | Upstox instrument file |
| 2026-11-28 | Python 3.14 wheels, Phase 2 | ✅ polars 2.2.0, duckdb 2.0.1, numba 0.68.1, pyarrow 26.0.1, TA-Lib 0.8.3 (macOS arm64) | `uv add` + live runs |
