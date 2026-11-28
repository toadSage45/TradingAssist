# Phase 0A Research Report — Engineering Foundations (Gemini Deep Research)

> **Provenance:** Gemini Deep Research output for prompt 0A in `docs/research-prompts/phase-0-foundations.md`, pasted into the Claude session on 2026-11-28 and saved here as received.
> **Formatting note:** the paste flattened the report's tables into run-on lines, which are kept as received. Line breaks were added at headings, and code blocks were wrapped in fences so they can be copied. No wording was changed.
> **Status:** input to Phase 0. It is **not** authoritative for regulatory values, which come from the 0B report. Its version pins are claims that `uv lock` will confirm. Known corrections are listed in `docs/IMPLEMENTATION_PLAN.md` → Appendix F → "Review notes".

---

## TradeAssist (nse-alpha-engine) Phase 0 Platform Engineering and SRE Research Blueprint (Late November 2026)

TradeAssist (nse-alpha-engine) enters Phase 0 in late November 2026 under a transformed Indian market-microstructure and regulatory regime: SEBI's Retail Algorithmic Trading Framework became mandatory across all Indian stock brokers on April 1, 2026—enforcing static IPv4 whitelisting for order endpoints, daily OAuth/2FA session resets, a 10 orders-per-second (OPS) registration threshold, a prohibition on unprotected MARKET orders (NSE/MSD/67753), and five-year audit-trail retention—while NSE's Closing Auction Session (CAS) took effect on August 3, 2026, ending continuous cash trading for F&O-eligible equities at 15:15 IST and extending equity derivatives to 15:40 IST. To build a single-user, asyncio-based Python execution and research foundation that satisfies these constraints without institutional infrastructure bloat, Phase 0 should standardize on CPython 3.14 (standard GIL, with 3.13 CI matrix parity), uv 0.13.10, PostgreSQL 18.7 + pgvector 0.8.7 (halfvec(1024)), Valkey 8.1.12, Parquet + DuckDB 2.0.1 + Polars 2.2.0, msgspec 0.22.0 / orjson 3.13.0 / Pydantic 2.14.4, and a custom lightweight Clock-driven asyncio engine split cleanly across an AWS ap-south-1 static-IP execution node and a dynamic-IP research node.

This dual-node split directly mirrors SEBI's operational enforcement boundary: broker static-IP validation applies strictly to order placement, modification, cancellation, and GTT calls, leaving market-data downloads, historical candles, corporate-filing fetches (curl_cffi), local BAAI/bge-large-en-v1.5 embedding inference (torch), and Anthropic SDK calls free to run on a dynamic-IP research host without polluting the execution container image or risking memory contention on the order-routing node. Core engineering risks center on silent behavior changes in late-2026 major releases—specifically Polars 2.0+ breaking row order on lazy joins, SQLAlchemy 2.1 dropping implicit greenlet installs, redis-py 8.x defaulting to RESP3, astral-sh/setup-uv v8+ removing floating major tags, stale Indian broker SDKs (smartapi-python 1.5.5), and YAML 1.1 sexagesimal corruption of unquoted NSE timestamps—all of which are mitigated structurally by the architecture, CI gates, and production configuration files detailed below.

## Executive Summary

TradeAssist's Phase 0 foundation rests on five engineering axioms dictated by Indian equity microstructure and operational reality as of late November 2026:

**Regulatory Compliance by Construction, Not Convention:** SEBI's retail algorithmic trading framework (mandatory since April 1, 2026 under circulars SEBI/HO/MIRSD/MIRSD-PoD/P/CIR/2025/0000013 and 2025/132) mandates static IPv4 whitelisting on order endpoints, daily OAuth/2FA session logout, an unregistered personal-algo ceiling under 10 OPS, prohibition of bare MARKET orders (NSE/MSD/67753), and five-year audit trail preservation. TradeAssist enforces these invariants via static AST pre-commit hooks, a client-side token-bucket throttler capped at 8 OPS, an append-only PostgreSQL SHA-256 hash chain archived daily to Amazon S3 Object Lock (COMPLIANCE mode), and a static-IP AWS ap-south-1 execution node isolated from dynamic-IP research workloads.

**Microstructure Accuracy for Post-August 2026 NSE Cash Equities:** Under NSE Circular 74/2026 (effective August 3, 2026), cash equities with active F&O contracts cease continuous trading at 15:15 IST and enter a 20-minute Closing Auction Session (CAS), prompting brokers to move F&O-stock intraday auto-square-off to 15:05 IST (Groww) and 15:12 IST (Zerodha). Simultaneously, NSE/CMTR/67133 enforces six price-banded tick sizes from ₹0.01 to ₹5.00. TradeAssist stores prices internally as integer paise, validates session and tick rules through a time-versioned YAML 1.2 ruleset (ruamel.yaml + Pydantic v2), and maintains is_cas_eligible per security in a canonical ISIN-keyed master refreshed daily at 08:00 IST.

**Deterministic Simulation-to-Live Parity Without Framework Lock-In:** Rather than adopting NautilusTrader mid-transition between its frozen v1 Cython core (1.231.0) and breaking v2 Rust release candidates (2.0.0rc9) with no first-party Indian broker support, TradeAssist adopts NautilusTrader's strongest architectural primitives—an injectable Clock (RealClock/SimClock), fixed-point integer prices, and execution-prioritized event dispatch—inside a lean, hexagonal Python 3.14 asyncio core.

**Lean Execution Footprint, Heavy Research Separation:** Multi-stage uv Docker builds isolate the slim execution image (stripping PyTorch's >538 MB wheel, sentence-transformers, anthropic, and curl_cffi completely) from the research image, while halfvec(1024) HNSW indexing in pgvector 0.8.7 reduces 1M-vector RAM and storage demand by 48% (from 8.51 GiB to 4.41 GiB) and ZSTD Parquet + DuckDB 2.0.1 compresses 5 years of 1-minute NSE bars across 250 equities into 0.87 GiB.

**Fail-Closed Operations and Zero-Disk-Secret Hardening:** A tri-layer persisted TRADING_HALTED latch (PostgreSQL + Valkey + fsync local sentinel file), systemd-bounded container supervision preventing crash-loop order storms, AWS SSM Parameter Store SecureString in-memory injection, AES-256-GCM AAD-bound daily token encryption, and an automated GitHub Actions deploy freeze during NSE market hours (08:00–16:00 IST) enforce strict operational discipline for a solo operator.

---

## T1: Python Runtime, Packaging, Code Quality, Typing, Architecture, Pre-Commit and Task Runner

### (a) Ecosystem and Version Landscape (Late November 2026)

Python 3.10 reached end-of-life on October 1, 2026, leaving Python 3.11, 3.12, and 3.13 in security-only maintenance (source-only security patches, no further binary bugfix releases), while Python 3.14 (released October 7, 2025; bugfix through October 2027; EOL October 2030) and Python 3.15 (released October 9, 2026; EOL October 2031) occupy active bugfix support. Across TradeAssist's numerical, async, and ML stack, Python 3.14 binary wheel support is complete, whereas seven-week-old Python 3.15 lacks PyPI classifiers in polars 2.2.0 and curl-cffi 0.17.0.

Library / ToolLatest Stable (Late Nov 2026)Release DateVerified Min PythonCPython 3.14 SupportFree-Threading (3.14t) Statusnumba0.68.12026-10-27>=3.10 (classifiers 3.10–3.15)Full wheels (cp314)Ships cp314t wheelspolars2.2.02026-11-24>=3.11 (classifiers 3.11–3.14)Full support (3.11–3.14)Not explicitly classifiednumpy2.5.52026-11-15cp312–cp315 wheels verified*Full wheels (cp314)Ships cp314t/cp315t wheelspydantic2.14.4 (core 2.50.5)2026-11-19>=3.10Full wheels (cp314)Ships cp314t/cp315t wheelstorch2.15.02026-10-28>=3.11Full wheels (cp314)Ships cp314t/cp315t wheelssentence-transformers6.3.02026-11-11>=3.11 (per 6.1.0 snapshot)*Full supportDepends on torch/depscurl-cffi0.17.02026-10-25>=3.10Full support (3.10–3.14)Classified Free Threadingasyncpg0.32.02026-10-06cp313–cp315 wheels verified*Full wheels (cp314)Ships cp314t/cp315t wheelspsycopg / psycopg-pool3.3.9 / 3.3.32026-11-12 / 09-22>=3.10 (3.10–3.15)Full wheels (cp314)Not verified for t buildsdhanhq2.3.02026-10-08Universal py3-none-any*Pure Python (verify deps)Untestedupstox-python-sdk2.31.02026-11-17Pure Python*Pure Python (verify deps)Untestedfyers-apiv33.3.0 (3.2.1 Oct 30)Post-Oct 30, 2026*Pure Python*Pure Python (verify deps)Untestedkiteconnect5.2.2 (5.2.1 Jul 23)Post-Jul 23, 2026*Not printed (pure py + Twisted)*Verify Twisted/autobahnUntestedsmartapi-python1.5.5Feb 2025 (stale)Undeclared (logzero/ws bug)Fragile on 3.14Untesteduv / poetry / pdm0.13.10 / 2.5.2 / 2.29.7Nov 24 / Nov 21 / Nov 5, 2026Rust binary / Py3*Full 3.14 + 3.15Fullruff0.17.62026-11-19Rust binary (py3-none)Full 3.14 + 3.15N/A (static analyzer)mypy / basedpyright / pyrefly / ty2.4.1 / 1.40.2 / 1.5.0 / 0.0.108Oct 28 / Oct 4 / Nov 19 / Nov 25, 2026>=3.10 (mypy) / binariesFull 3.14mypy ships cp314timport-linter / tach / PyTestArch2.17 / 0.35.x / 5.1.1Nov 18 / Oct 6, 2026 / N/A*>=3.8 (2.0 meta)* / Rust / Py3*Full 3.14N/Apre-commit / pre-commit-uv4.7.0 / 4.4.3Oct 12 / Nov 17, 2026Py3* / >=3.11 (3.11–3.15)Full 3.14N/Ajust / poethepoet1.59.0 / 0.48.0Oct 14, 2026 / Post-Jul 2026*Rust binary / Py3*FullN/A

*Note: Exact Requires-Python metadata strings or day-of-month upload dates marked with * were not printed verbatim in the retrieved PyPI summary excerpts; verified wheel tags and release windows are stated directly.

### (b) Options Evaluated and Engineering Trade-Offs

Selecting between CPython 3.12, 3.13, and 3.14 hinges on maintenance runway and native extension readiness. Python 3.12 is already past bugfix support and beginning to lose downstream support (NautilusTrader 2.0.0rc7 dropped 3.12 in October 2026). Python 3.13 entered security-only maintenance in October 2026, whereas Python 3.14 retains bugfix releases until October 2027 (EOL October 2030) and defaults to deferred annotation evaluation (PEP 649 / PEP 749). Although free-threaded CPython (3.14t) now has wheels for numba, numpy, torch, pydantic, asyncpg, and uvloop, a 2026 backend engineering assessment reports a 5–10% single-thread slowdown under nogil builds, orjson 3.13.0 still falls back to Rust source compilation on free-threaded installs, and third-party broker SDKs carry untested thread-safety risks. Because TradeAssist executes single-threaded asyncio I/O on the order hot path while offloading heavy math to GIL-releasing Rust (polars), LLVM (numba), and PyTorch C++ kernels, free-threading introduces risk without throughput gain.

For package management, Poetry 2.5.2 (now supporting PEP 621 [project] tables) and PDM 2.29.7 remain viable, yet uv 0.13.10 dominates 2026 Python workflows by unifying interpreter provisioning, deterministic cross-platform uv.lock resolution, PEP 735 [dependency-groups], and rapid Docker layer caching inside one static Rust binary.

In static type checking, mypy 2.4.1 made its faster native parser the default and stabilized parallel checking (-n auto, reported up to 5x faster with 8 workers in its release notes), while crucially preserving the pydantic.mypy plugin and mature SQLAlchemy 2 typed-ORM checking. basedpyright 1.40.2 adds stricter rules and open-source editor tooling over Microsoft's Pyright (1.1.414), but lacks mypy plugins. Meta's Pyrefly 1.5.0 (GA since May 12, 2026) reached 100% pass rate across all 146 typing-spec test files with built-in Pydantic support and millisecond incremental IDE diagnostics, yet monthly minor releases still introduce breaking diagnostic renames (seven breaking changes in 1.5.0). Astral's ty (0.0.108, now under OpenAI) remains in beta (0.0.x), omits a --strict preset and mypy plugins, and recently required patching a use-after-free advisory in <0.0.84.

For architecture boundaries, import-linter 2.17 enforces declarative layers and forbidden contracts inside pyproject.toml, whereas Rust-based tach (0.35.x) runs faster and checks explicit module public APIs via a separate tach.toml graph, and PyTestArch 5.1.1 couples architectural rules to pytest execution latency. For task running, make suffers tab fragility and clunky parameters; nox targets multi-interpreter library test matrices (exact late-2026 PyPI version not verified here since it is not selected); and poethepoet 0.48.0 integrates neatly into pyproject.toml but requires an active Python environment. just 1.59.0 is a standalone Rust command runner that uniformly orchestrates uv, Docker Compose, Alembic, SOPS, and AWS SSM workflows.

### (c) Recommended Architecture and Decision

Standardize on CPython 3.14 (standard GIL, requires-python = ">=3.13,<3.15"), uv 0.13.10, ruff 0.17.6 for linting and formatting, mypy 2.4.1 (--strict + pydantic.mypy) as the blocking CI type gate (with Pyrefly 1.5.0 recommended optionally for fast interactive IDE LSP feedback), import-linter 2.17 for hexagonal and execution-isolation contracts, pre-commit 4.7.0 + pre-commit-uv 4.4.3, and just 1.59.0 as the task runner.

### (d) NSE / SEBI 2026 and Operational Pitfalls

Three domain hazards govern T1. First, Indian broker SDK hygiene lags modern Python releases: smartapi-python 1.5.5 (February 2025) omits logzero and websocket-client from its declared dependencies and writes surprise ./logs/ folders into the working directory, while kiteconnect 5.1.0 initially shipped missing the SEBI-mandated market_protection argument (breaking all API market orders on April 1, 2026) and wraps Twisted for WebSocket ticks. TradeAssist must isolate broker SDKs behind thin adapter protocols—preferring direct async httpx/websockets calls where broker APIs are clean—and test CI across both Python 3.13 and 3.14. Second, Ruff's DTZ (flake8-datetimez) rules catch naive datetime.now() calls but do not block datetime.now(UTC) calls that break SimClock determinism, nor do they reject bare MARKET order payloads barred under NSE/MSD/67753; dedicated AST guardrails are mandatory. Third, importing torch, sentence_transformers, anthropic, or curl_cffi inside tradeassist.apps.execution or tradeassist.domain will crash the slim execution container at boot; import-linter forbidden contracts catch this statically on every commit.

### (e) Implementation and Verification Specification

Configure Ruff 0.17.6 with rule categories E, F, W, I, UP, B, SIM, ASYNC, DTZ, TD, FIX, S, TID, RUF, PERF, PIE, PT, using flake8-tidy-imports (TID251) to ban yaml (PyYAML), requests, and time.sleep inside application code, and FIX/TD to reject unresolved FIXME and unticketed TODO tags. Pair Ruff with scripts/ast_guardrails.py (provided in the Production Code section) to ban direct wall-clock calls outside src/tradeassist/core/clock.py and ban OrderType.MARKET / order_type="MARKET" literals across src/. Gate every commit and PR on ruff check, ruff format --check, mypy --strict -n auto, lint-imports, and ast_guardrails.py.

### (f) Risks, Fallbacks and Evolution Path

If a mandatory broker SDK breaks under CPython 3.14 due to PEP 649 annotation changes or transitive C-extension regressions (such as redis-py issue #4654 where pinned Invoke 2.2.0 caused a buffer overflow on Python 3.14), the >=3.13,<3.15 floor and dual-version CI matrix permit an immediate one-line Dockerfile rollback to python:3.13-slim-bookworm. Once Pyrefly stabilizes diagnostic naming beyond 1.5.x and passes full verification against SQLAlchemy 2.1 and Polars 2.2, it can replace mypy in CI for sub-second checks; tach can be added later if module count grows past ~50k LOC.

---

## T2: Configuration, Time-Versioned Market Rules and Money Representation

### (a) Ecosystem and Version Landscape (Late November 2026)

LibraryLatest StableRelease DateVerified Min PythonKey Technical Profilepydantic2.14.42026-11-19>=3.10Rust pydantic-core 2.50.5; strict frozen models, JSON Schemapydantic-settings2.16.32026-11-13Aligns with Pydantic v2 (>=3.10)*env_nested_delimiter, secrets_dir, settings_customise_sourcesruamel.yaml0.19.1 (clib 0.2.15 / clibz 0.3.7)2026-01-02Universal py3 wheel*YAML 1.2 compliant; eliminates YAML 1.1 sexagesimal & boolean trapsPyYAML6.0.42026-11-20>=3.10 (wheels 3.10–3.15)YAML 1.1 only — unsafe for unquoted HH:MM market timesstrictyaml1.7.32023-03-10Legacy (>=3.7)Dormant for >3.5 years — reject

### (b) Options Evaluated and Engineering Trade-Offs

YAML Parser (ruamel.yaml vs PyYAML vs strictyaml): PyYAML 6.0.4 implements YAML 1.1, under which unquoted colon-separated times such as 9:15, 15:15, or 15:30:00 are silently parsed as base-60 sexagesimal integers (555, 915, 55800), while unquoted tokens like NO or ON coerce to booleans. In an NSE ruleset containing session timestamps (9:15, 15:15, 15:35, 15:40), a single unquoted edit parsed by PyYAML silently corrupts session cutoffs. ruamel.yaml 0.19.1 implements YAML 1.2 natively, keeping unquoted time strings as strings and rejecting sexagesimal coercion. Because strictyaml 1.7.3 has received no release since March 2023, pairing ruamel.yaml.YAML(typ="safe") with strict frozen Pydantic v2 models (extra="forbid") provides both YAML 1.2 safety and rich cross-field schema validation.

Money and Price Representation (float64 vs Decimal vs Integer Paise vs Nautilus Fixed-Point): Binary IEEE-754 float64 cannot represent decimal ticks exactly (0.10 + 0.20 != 0.30), breaking modulo tick-grid checks and accumulating ledger rounding drift. Python's decimal.Decimal is exact but incurs substantial per-object allocation overhead, cannot run inside Numba @njit loops, and creates friction with Polars/Arrow buffers. NautilusTrader solves this via fixed-point integer primitives (i128/u128 in its Rust v2 core, exposing Decimal where needed across FFI). For NSE cash equities—where the smallest statutory tick under NSE/CMTR/67133 is ₹0.01 (1 paise)—representing prices and balances as 64-bit integer paise (1 INR = 100 paise) delivers exact arithmetic, zero heap-object overhead, native int64 compatibility across Numba, Polars, and PostgreSQL BIGINT, and instant exact tick alignment (price_paise % tick_paise == 0).

### (c) Recommended Architecture and Decision

Compose a frozen root AppSettings(BaseSettings) in pydantic-settings 2.16.3 using env_prefix="TRADEASSIST_", env_nested_delimiter="__", extra="forbid", and explicit SecretStr typing on all credentials, overriding settings_customise_sources so precedence runs: explicit init kwargs (tests) → environment variables → AWS SSM Parameter Store SecureString source (prod) or tmpfs secrets_dir="/run/secrets" → non-secret TOML/YAML defaults.

Store all NSE session timings, CAS windows, broker intraday square-off cutoffs, SEBI rate caps, NSE/CMTR/67133 tick bands, and statutory fee schedules in a Git-tracked config/market_rules.yaml parsed via ruamel.yaml 0.19.1 into immutable MarketRuleVersion records keyed by [effective_from, effective_to]. A Pydantic @model_validator(mode="after") enforces strictly ascending effective_from dates, zero overlaps, zero calendar gaps (prev.effective_to + 1 day == curr.effective_from), and an open-ended terminal version (effective_to is None). Backtests query rules.for_date(clock.today_ist()), guaranteeing pre-August 2026 historical replays use 15:30 cash close while post-August 3, 2026 replays enforce 15:15 F&O CAS cutoffs. Across the codebase, enforce strict precision boundaries: Paise = NewType("Paise", int) for all prices, order limits, fills, and balances; decimal.Decimal (ROUND_HALF_UP to 0.01 INR) strictly inside the statutory fee/tax calculator; and float64 strictly inside vectorized indicator calculations before conversion to Paise at the signal-to-order boundary.

### (d) NSE / SEBI 2026 and Operational Pitfalls

Exact 2026 NSE equity intraday friction math demonstrates why statutory fee tables belong directly in market_rules.yaml and inside pre-trade expectancy gates. Under Zerodha's verified 2026 NSE intraday equity schedule—brokerage min(0.03%, ₹20) per executed order, STT 0.025% sell-side, NSE transaction charge 0.00307% both sides, SEBI turnover fee ₹10/crore (0.0001%) both sides, stamp duty 0.003% buy-side, and 18% GST on brokerage plus transaction and SEBI charges—combined with conservative round-trip bid-ask/MPP slippage of 5 bps (0.025% per leg), tight-stop scalping suffers severe R-multiple erosion. On a ₹5,00,000 account risking 1% (1R = ₹5,000), a 0.20% stop requires ₹25,00,000 notional and surrenders ₹2,184 (0.44R) to friction (₹934 statutory + ₹1,250 slippage), collapsing a nominal 2:1 setup to 1.09:1 effective R:R and raising the breakeven win rate from 33.3% to 47.9%. Widening the stop to 0.75%–1.00% caps total friction at 0.09R–0.12R (36.5%–37.4% breakeven win rate). Simultaneously, post-August 3, 2026 CAS rules end continuous trading for F&O-eligible cash equities at 15:15 IST, pushing broker auto-square-off cutoffs to 15:05 IST (Groww) and 15:12 IST (Zerodha).

### (e) Implementation and Verification Specification

Commit config/market_rules.yaml and enforce three CI tests: (1) schema and timeline continuity validation verifying zero overlaps, zero gaps, and YAML 1.2 string preservation on all HH:MM timestamps; (2) exact statutory-charge reconciliation against Zerodha's published calculator example (buy 1,000 @ ₹400, sell 1,000 @ ₹440 -> ₹840,000 turnover -> total charges ₹200.62: brokerage ₹40.00, STT ₹110.00, exchange txn ₹25.79, SEBI ₹0.84, stamp duty ₹12.00, GST ₹11.99); and (3) Hypothesis property tests asserting round_to_tick(price_paise, tick_paise) % tick_paise == 0 across all six NSE/CMTR/67133 price bands.

### (f) Risks, Fallbacks and Evolution Path

NSE reviews tick bands monthly and may expand CAS beyond Phase 1 F&O stocks or revise STT/IPFT rates via circulars. Appending new effective-dated blocks to market_rules.yaml—never mutating historical entries—preserves full backtest and tax-ledger reproducibility across regulatory eras.

---

## T3: Time, Injectable Clock, NSE Calendars, Scheduling and NTP

### (a) Ecosystem and Version Landscape (Late November 2026)

Library / ServiceLatest StableRelease DateVerified Min PythonNotes for NSE Intradayzoneinfo (stdlib) + tzdataBuilt-in / 2026.xOngoing>=3.9Zero-DST Asia/Kolkata (UTC+05:30); native Polars/Postgres interopwhenever0.11.02026-10-02>=3.10Rust-backed; statically separates Instant vs ZonedDateTimependulum3.3.02026-10-12>=3.10 (3.10–3.15 + t)Rust-accelerated; subclasses datetime (ORM/Pydantic edge cases)pandas_market_calendars5.6.12026-11-13pandas >= 2.3 (Py 3.15 ok)PR #479 (v5.5.0, Oct 2026) overhauled NSE calendar + 2026–2027 holidaysexchange_calendars4.13.3Post-Jul 2026*Not printed (4.13.2 py312+)*No XNSE calendar (XBOM only)APScheduler3.11.3 (4.0.0a6 alpha)2026-06-28 (4.0a6 Apr 2025)Pure Py3*v4 still alpha; binds to real wall-clock (breaks SimClock parity)Amazon Time Sync (chrony)Link-local 169.254.169.123AWS nativeOS serviceSub-millisecond NTP sync inside AWS ap-south-1 VPC

### (b) Options Evaluated and Engineering Trade-Offs

Clock Abstraction Patterns (NautilusTrader vs backtrader vs zipline): Historical Python backtesters diverge sharply on time modeling. backtrader follows a bar-arrival clock model, advancing simulation time implicitly as bars arrive rather than providing an asynchronous timer interface; zipline-reloaded drives synchronous daily/minute execution off a rigid exchange_calendars bar clock. Neither translates cleanly to an asyncio live WebSocket/REST OMS. By contrast, NautilusTrader decouples wall time from simulation time via an explicit Clock abstraction (LiveClock vs TestClock) with nanosecond resolution and unified timer/event scheduling across backtest and live runs. Adopting NautilusTrader's injectable Clock design inside TradeAssist's asyncio runtime enables fast-forward simulation of full trading sessions without real-time sleeps.

Datetime Library & Polars Interop (zoneinfo vs pendulum vs whenever): Because Asia/Kolkata (UTC+05:30) has no Daylight Saving Time, the main failure modes are naive-vs-aware mixing and UTC-vs-IST date rollovers between 00:00 and 05:30 IST. pendulum 3.3.0 subclasses stdlib datetime, creating serialization edge cases across ORMs and Pydantic, while whenever 0.11.0—though type-theoretically cleaner—requires .py_datetime() conversion at every Polars, asyncpg, and broker boundary. Standardizing on timezone-aware stdlib datetime (UTC internally, ZoneInfo("Asia/Kolkata") for session cutoffs and logs) paired with Ruff DTZ rules delivers zero-friction interop with Polars (pl.Datetime("us", "UTC").dt.convert_time_zone("Asia/Kolkata")), asyncpg (TIMESTAMPTZ), and msgspec.

NSE Trading Calendar & Scheduling: exchange_calendars 4.13.3 omits XNSE altogether (providing only BSE's XBOM). Conversely, pandas_market_calendars 5.6.1 overhauled its NSE calendar in v5.5.0 (October 4, 2026, PR #479) with curated 2026–2027 holidays, era-dependent trading hours, weekday Muhurat sessions, and the 2021 NSE outage. Even so, static package tables cannot be trusted alone for live trading: NSE schedules weekend Muhurat trading (e.g., Sunday, November 8, 2026), special Union Budget Saturday sessions, ad-hoc election closures, and settlement holidays (such as February 19, March 19, and August 26, 2026) where markets trade normally while T+1 clearing halts. Meanwhile, NSE's live endpoint (https://www.nseindia.com/api/holiday-master?type=trading) sits behind Akamai Bot Manager and intermittently blocks cloud IP ranges. For intraday scheduling, APScheduler 4.x has remained in alpha (4.0.0a6, April 2025) for over 18 months, and APScheduler 3.11.3 binds to real wall-clock time. A ~120-line Clock-driven AsyncScheduler covers TradeAssist's ~15 daily lifecycle events with zero external scheduler risk and exact SimClock parity.

### (c) Recommended Architecture and Decision

Inject a Clock Protocol (RealClock in live/paper, SimClock backed by a (wake_ns, seq, asyncio.Future) min-heap in tests/backtests) into every service and scheduler. Build a three-tier NseCalendar: (1) an authoritative Git-versioned config/nse_calendar_overrides.yaml for weekend Muhurat/Budget sessions, election closures, and settlement holidays; (2) pandas_market_calendars 5.6.1 (NSE) loaded once at startup into pure-Python date sets (keeping Pandas off the execution hot path); and (3) a 07:30 IST Research Node reconciliation job fetching nseindia.com/api/holiday-master?type=trading via curl_cffi (impersonate="chrome124") and sending a Telegram alert on any drift rather than auto-mutating live trading state. On the AWS ap-south-1 Execution Node, configure /etc/chrony.conf with server 169.254.169.123 prefer iburst and makestep 0.1 3 (step only on boot, slew smoothly during runtime), scrape node_timex_offset_seconds via Prometheus node_exporter (warn >50 ms, page >100 ms), and run a 08:45 IST pre-market gate parsing chronyc -c tracking that asserts TRADING_HALTED if clock skew exceeds 100 ms or synchronization is lost.

### (d) NSE / SEBI 2026 and Operational Pitfalls

Never configure makestep to step the clock backward during active market hours, as backward jumps corrupt monotonic bar ordering and timer queues. Use clock.monotonic_ns() exclusively for rate-limiter buckets, elapsed timeouts, and watchdog heartbeats, reserving clock.now_utc() for event timestamps and calendar evaluations. In Polars pipelines, store Parquet timestamps in UTC (Datetime("us", "UTC")) and convert lazily to Asia/Kolkata strictly for session boundary filtering (09:15, 15:15, 15:30).

### (e) Implementation and Verification Specification

Implement src/tradeassist/core/clock.py (full code in the Production Code section). Unit-test SimClock to confirm deterministic FIFO tie-breaking on identical wake timestamps, leak-free waiter cancellation, and accurate AsyncScheduler execution across a standard post-CAS session versus an overridden weekend Muhurat date (2026-11-08). On EC2 provisioning, verify chronyc sources selects ^* 169.254.169.123 with sub-millisecond offset.

### (f) Risks, Fallbacks and Evolution Path

If Akamai persistently blocks nseindia.com/api/holiday-master from cloud egress IPs, the 07:30 IST reconciliation probe degrades gracefully to a warning alert while Layers 1 and 2 plus broker morning auth continue operating safely.

---

## T4: Indian Broker Instrument Masters, Canonical Model and Authoritative NSE Feeds

### (a) Ecosystem and Broker Scrip Master Landscape (Late November 2026)

Indian brokers publish heterogeneous scrip master schemas with incompatible primary keys, numeric encodings, and field coverage.

BrokerAuthoritative Download URLFormat & SizeUpdate Window (IST)Primary Key / IDVerified Fields & Critical QuirksZerodha Kitehttps://api.kite.trade/instruments (or /NSE)CSV (large dump; exact MB unpublished)Daily ~08:30 AMinstrument_token, exchange:tradingsymbolexchange_token, tick_size, lot_size, instrument_type, segment. Omits ISIN and isCasEligible.Dhan (DhanHQ v2)https://images.dhan.co/api-data/api-scrip-master-detailed.csv (compact: api-scrip-master.csv)CSV (exact MB & refresh minute unpublished)Daily morningSecurity ID + ExchangeSegmentIncludes 12-char ISIN, trading symbol, exchange segment, instrument metadata.Upstoxhttps://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz (complete.json.gz)Gzipped JSON (~60 MB uncompressed per upstox_instrument_query)Daily morninginstrument_key (NSE_EQ|INE002A01018)Embeds ISIN in instrument_key for cash equities; includes exchange_token, segment, instrument_type. (No CSV URL verified in docs.)FYERS (API v3)https://public.fyers.in/sym_details/NSE_CM_sym_master.json (CSV: NSE_CM.csv)JSON / CSV (exact MB unpublished)Daily morningFYERS symbol / tokenVerified fields include isCasEligible (bool, Aug 2026), tradeStatus, qtyFreeze, upperPrice, lowerPrice. (Verify full key names against live file before coding parser.)Angel One (SmartAPI)https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.jsonJSON (~36 MB, ~1.53 lakh rows in Nov 2026 per IndFolio)Daily morning (live contracts only)token + exch_segQuirks: ALL numbers are strings; tick_size & strike are multiplied by 100 ("5.000000" = ₹0.05); expired contracts vanish daily.

### (b) Options Evaluated and Engineering Trade-Offs

Relying on a single broker master exposes execution logic to missing ISIN columns (Zerodha), missing CAS flags, or broker-side stale tick sizes. TradeAssist therefore cross-reconciles the active broker scrip master against four authoritative NSE reference sources:

- F&O Underlying List & Lot Sizes: https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv and daily NSE_FO_contract_ddmmyyyy.csv.gz (supplemented by the daily F&O ban file fo_secban_ddmmyyyy.csv and API fallback https://www.nseindia.com/api/market-data-pre-open?key=FO). Because CAS Phase 1 applies to all cash-segment equities with active derivative contracts, this feed provides authoritative ground truth for is_cas_eligible.
- Tick-Size Schedule (NSE/CMTR/67133, effective April 15, 2025): Reviewed monthly by NSE across six closing-price bands: <₹250 → ₹0.01; ₹250–₹1,000 → ₹0.05; >₹1,000–₹5,000 → ₹0.10; >₹5,000–₹10,000 → ₹0.50; >₹10,000–₹20,000 → ₹1.00; and >₹20,000 → ₹5.00. Because NSE revises individual security ticks on a monthly review cadence rather than intraday spot crossings, live orders must obey the broker master's daily tick_size while alerting on unexplained deviations from circular bands.
- Daily Price Bands / Circuit Limits: NSE's daily sec_list.csv price-band report (cross-checked against FYERS upperPrice/lowerPrice and Kite quote upper_circuit_limit/lower_circuit_limit).
- Sectoral Index Constituents: https://www.niftyindices.com/IndexConstituent/ind_nifty50list.csv, ind_niftybanklist.csv, ind_niftyitlist.csv, and sibling Nifty sectoral CSVs.

### (c) Recommended Architecture and Decision

Model instruments canonically in PostgreSQL across three tables (instruments_canonical, instrument_broker_mappings, instrument_symbol_history) keyed by (isin, exchange, segment) (e.g., NSE_EQ:INE002A01018) rather than mutable trading symbols or broker tokens. Corporate renames (e.g., ZOMATO → ETERNAL) leave the canonical ISIN untouched while appending an effective-dated row to instrument_symbol_history, preserving seamless historical Parquet joins. Store explicit series (EQ, BE, BZ, SM, ST), is_fo_underlying, is_cas_eligible, tick_size_paise, lot_size, price_band_pct, and upper_circuit_paise / lower_circuit_paise. Hard-restrict intraday MIS strategy eligibility strictly to series == "EQ" with active trade status, blocking Trade-for-Trade (BE), GSM (BZ), and SME (SM/ST) series before signal generation.

### (d) NSE / SEBI 2026 and Operational Pitfalls

Three failure modes recur in NSE cash operations. First, overnight EQ ↔ BE surveillance flips under ASM/ESM rules silently disqualify a stock from intraday MIS shorting or square-off; daily diffing must automatically strip newly moved BE stocks from the tradable universe. Second, because Zerodha Kite's CSV omits ISIN and recommends downloading around 08:30 IST, Kite integrations must bridge via exchange_token or tradingsymbol against Upstox/Dhan/FYERS ISIN masters. Third, Angel One's OpenAPIScripMaster.json multiplies tick_size by 100 as strings ("5.000000" = 5 paise); normalize directly to Paise via int(round(Decimal(raw_tick))) rather than dividing into float and re-multiplying.

### (e) Implementation and Verification Specification

Run the Daily 08:00 IST Instrument Refresh Pipeline via AsyncScheduler:

1. At 08:00 IST, fetch the primary broker scrip master plus FYERS NSE_CM_sym_master.json, Dhan detailed CSV, NSE fo_mktlots.csv, sec_list.csv, and Nifty sectoral CSVs (re-fetching Kite at 08:32 IST if Kite is primary).
2. Parse into staging structs via Polars/msgspec and enforce an invariant gate—aborting the swap and firing a CRITICAL Telegram alert if NSE EQ count < 1,800, any Nifty 50 anchor (INE002A01018, INE040A01034, INE467B01029) is missing, any EQ row has null ISIN or tick_size_paise <= 0, or >5% of yesterday's active universe disappears.
3. Compute a structured diff (added, removed, renamed, eq_to_be_flips, cas_eligibility_changes, tick_size_changes), archive the snapshot to s3://.../instruments/date=YYYY-MM-DD/master.parquet, atomically swap active Postgres rows in one transaction, and push the diff digest to Telegram.
4. At 08:55 IST, run a fail-closed readiness gate asserting master.trading_date == clock.today_ist(); if stale, engage TRADING_HALTED.

### (f) Risks, Fallbacks and Evolution Path

If nsearchives.nseindia.com throttles AWS ap-south-1 requests at 08:00 IST, fall back automatically to public broker CDNs—FYERS NSE_CM_sym_master.json (supplying isCasEligible and circuit bounds) plus Dhan detailed CSV (images.dhan.co, supplying ISIN)—so live trading never depends on scraping nseindia.com during the pre-market critical path.

---

## T5: PostgreSQL, pgvector, ORM, Migrations, Tamper-Evident Audit Log, Data Lake and Backups

### (a) Ecosystem and Version Landscape (Late November 2026)

ComponentLatest StableRelease DateSupport / Min PythonPhase 0 SelectionPostgreSQL 1919.02026-11-19 (9 days old)EOL Nov 19, 2031Defer until 19.2+PostgreSQL 1818.72026-11-12 (GA Sep 25, 2025)EOL Nov 14, 2030Selected (Exec + Research)PostgreSQL 17 / 1617.12 / 16.162026-11-12EOL Nov 2029 / Nov 2028Older than 18.7pgvector (PG extension)0.8.72026-10-01Iterative scans + halfvecSelected (Research Node)pgvector (Python client)0.5.12026-10-08>=3.10, SQLAlchemy >=2.0SelectedSQLAlchemy2.1.9 (2.0.58 maint.)2026-11-16>=3.11 ([asyncio] required!)Selected (2.1.9[asyncio])asyncpg0.32.02026-10-06cp313–cp315 verified*; PG 19 + ALPNSelected (Primary async driver)psycopg / psycopg-pool3.3.9 / 3.3.32026-11-12 / 09-22>=3.10 (3.10–3.15)Optional sync tooling onlyalembic1.20.12026-10-21Universal py3*Selectedalembic-postgresql-enum1.11.12026-10-27Universal py3*Optional (prefer CHECK constraints)duckdb2.0.12026-11-20>=3.11.0 (cp312-abi3)Selected (Market-Data Lake)polars2.2.02026-11-24>=3.11 (3.11–3.14)Selected (Lake + Research)

### (b) Options Evaluated and Engineering Trade-Offs

PostgreSQL 16 vs 17 vs 18 vs 19: PostgreSQL 19.0 shipped on November 19, 2026 with REPACK (CONCURRENTLY), pg_plan_advice, parallel autovacuum, and JIT disabled by default. Adopting a nine-day-old .0 release in live trading risks early extension packaging delays (pgvector, RDS, pgBackRest). PostgreSQL 18.7 delivers 14 months of production hardening, asynchronous I/O (io_method), and four full years of community support (EOL November 2030).

TimescaleDB vs Native Partitioning: TimescaleDB (rebranded Tiger Data) splits between an Apache-2.0 core and the source-available Timescale License (TSL) for compression and continuous aggregates, cannot run on AWS RDS, and complicates major upgrades. Because OHLCV bars live in Parquet + DuckDB rather than Postgres, native declarative RANGE partitioning on audit.event_log (monthly) and orders provides fast pruning and instant DETACH PARTITION archival with zero non-core extensions.

pgvector HNSW vs IVFFlat & Market-Data Lake Sizing: For daily-ingested NSE corporate filings and news embedded with BAAI/bge-large-en-v1.5 (1024 dimensions), HNSW beats IVFFlat because HNSW supports continuous inserts without periodic K-means retraining and pairs with pgvector 0.8.x iterative index scans to preserve recall under SQL WHERE filters (symbol, published_at). Illustrative benchmarks cited for pgvector 0.8 HNSW place top-10 p95 latency around 8–25 ms at 1M vectors depending on instance sizing and ef_search. Crucially, using halfvec(1024) (16-bit floats) cuts table-plus-HNSW (m=16) footprint nearly in half—from 8.51 GiB to 4.41 GiB at 1M vectors and from 42.54 GiB to 22.04 GiB at 5M vectors. On the analytical side, five years of 1-minute OHLCV bars across 250 NSE equities (117.2M rows) compress from 6.33 GiB raw to just 0.87 GiB in ZSTD Parquet, while 125M five-year audit rows compress from 93.1 GiB in Postgres heap+indexes to 9.3 GiB in S3 Parquet. Parquet + DuckDB 2.0.1 + Polars 2.2.0 therefore eliminates the operational overhead and BSL 1.1 license constraints of ArcticDB and avoids running dedicated ClickHouse, QuestDB, or TimescaleDB daemons below multi-terabyte tick scales.

ORM, Async Driver, Hosting & Backups: Pairing SQLAlchemy 2.1.9 (sqlalchemy[asyncio]) + asyncpg 0.32.0 (with a raw asyncpg escape hatch for bulk COPY) beats psycopg3 in late 2026 because pgvector-python 0.5.1 has an open memory leak in psycopg3 register_vector_async (fix queued in unreleased 0.5.2), while SQLAlchemy 2.1.0 stopped auto-installing greenlet (making the [asyncio] extra mandatory). On hosting, independent 2026 Mumbai (ap-south-1) cost analyses put RDS db.t4g.small Single-AZ + 20 GB gp3 at ~$33.28/mo (compute $30.66 + storage $2.62), db.t4g.medium Multi-AZ at ~$121.90/mo compute alone, and note roughly a ~93% RDS markup over raw Graviton EC2—whereas an EC2 t4g.large (2 vCPU, 8 GiB) runs ~$32.70/mo plus $3.65 for 40 GB gp3 and $3.65 for a static IPv4. Running self-managed PostgreSQL 18.7 on the Execution Node with pgBackRest streaming continuous WAL + incremental physical backups to S3 ap-south-1 (enabling exact-second Point-in-Time Recovery, unlike pg_dump)—paired with weekly logical pg_dump -Fc restore drills for major-upgrade portability—keeps total Execution Node hosting near $40/mo with sub-millisecond loopback database access.

### (c) Recommended Architecture and Decision

Deploy PostgreSQL 18.7 via Docker on the Execution Node strictly for OLTP state (orders, fills, positions, instruments, system_state, audit.event_log) backed by pgBackRest continuous WAL archiving to S3 ap-south-1 and daily EOD Parquet export of audit.event_log into an S3 Object Lock (COMPLIANCE mode, 1,826-day retention) bucket. Deploy a separate PostgreSQL 18.7 + pgvector 0.8.7 instance on the Research Node using halfvec(1024) + HNSW (m=16, ef_construction=64, hnsw.iterative_scan = relaxed_order) so memory-intensive HNSW builds (maintenance_work_mem) never contend with order execution. Store all market-data history in Hive-partitioned ZSTD Parquet queried via Polars 2.2.0 and DuckDB 2.0.1.

### (d) NSE / SEBI 2026 and Operational Pitfalls

Four concrete database pitfalls must be neutralized in Phase 0. First, Alembic autogenerate traps: native PG enums drift unless alembic-postgresql-enum 1.11.1 is installed (prefer VARCHAR + CHECK constraints in Phase 0), monthly child partition tables (audit.event_log_p2026_11) will be scheduled for op.drop_table() unless excluded in env.py's include_object, pgvector HNSW indexes require explicit registration, and triggers/REVOKE grants must live in hand-written migrations. Second, Polars 2.0+ breaking row order: since Polars 2.0 (October 6, 2026), LazyFrame.collect() runs on the streaming engine by default and does not preserve row order across join, group_by, or unpivot—every OHLCV merge must pass maintain_order="left" or end with .sort(["isin", "ts_utc"]). Third, unstable JSON in audit hashes: hashing jsonb::text breaks verification across serializer updates; always store orjson.dumps(payload, option=orjson.OPT_SORT_KEYS) in a TEXT column and hash that exact stored text inside the trigger. Fourth, S3 Object Lock can only be enabled at bucket creation—provision the SEBI 5-year compliance bucket with Object Lock + versioning + SSE-KMS + SHA-256 checksums on Day 1.

### (e) Implementation and Verification Specification

Apply migrations/audit_hash_chain.sql (provided in the Production Code section). In CI against pgvector/pgvector:pg18, verify alembic upgrade head from empty state, assert tradeassist_app receives permission/trigger errors on UPDATE, DELETE, and TRUNCATE against audit.event_log, verify SHA-256 chain recomputation passes 100%, and exercise pg_dump restore parity.

### (f) Risks, Fallbacks and Evolution Path

If embeddings grow past 5M documents on constrained RAM, add a GENERATED ALWAYS AS (binary_quantize(embedding)::bit(1024)) STORED column indexed with bit_hamming_ops (128 bytes/vector, 32x smaller than float32) for fast coarse retrieval followed by halfvec(1024) reranking. If solo DBA overhead becomes undesirable later, migrate OLTP cleanly to Single-AZ RDS PostgreSQL 18 (db.t4g.small, ~$33/mo in Mumbai) via logical replication.

---

## T6: In-Memory State, Messaging Streams, In-Process Event Bus and Serialization

### (a) Ecosystem and Version Landscape (Late November 2026)

ComponentLatest StableRelease DateLicenseVerified Min Python / NotesValkey 8.18.1.122026-11-18BSD-3-Clause (Linux Foundation)Maintenance to Mar 2028; extended security to Mar 2030Valkey 9.0 / 9.1 / 9.29.0.8 / 9.1.4 / 9.2.0Nov 18–19, 2026BSD-3-Clause9.0 adds HEXPIRE + zero-copy replies; 9.2 is 9 days oldRedis Open Source8.10Jul 2026Tri-license: RSALv2 / SSPLv1 / AGPLv3Redis Stack 6.2/7.2/7.4 EOL Dec 2025 (merged into Redis 8)Dragonfly2.1+2026DSAL (replaced BSL 1.1 at v2.1)Shared-nothing C++; multi-key txn/script caveatsredis (redis-py)8.2.02026-11-23MIT>=3.11; redis.asyncio + hiredis; RESP3 default in 8.xnats-py2.17.02026-11-17Open Source*Classifiers 3.7–3.13pyzmq27.3.02026-11-03BSD-3 / LGPLcp312-abi3 + cp314t/cp315t wheelsmsgspec0.22.02026-09-29BSD-3*>=3.10 (3.10–3.15 + t); JSON + MsgPack + C Structorjson3.13.02026-10-07 (PyPI)Apache-2.0 / MIT (+ MPL-2.0)>=3.10; fastest dict JSON + OPT_SORT_KEYS

### (b) Options Evaluated and Engineering Trade-Offs

Valkey vs Redis vs Dragonfly: Following Redis's 2024 source-available switch and May 2025 tri-licensing (adding AGPLv3), Valkey became the Linux Foundation BSD-3-Clause default—adopted as AWS ElastiCache's default engine (20% cheaper on provisioned nodes and ~33% cheaper on Serverless than Redis OSS). Dragonfly moved from BSL 1.1 to the Dragonfly Source-Available License (DSAL) in v2.1.0 and requires careful compatibility validation for multi-key transactions across its sharded execution threads. Between Valkey lines, Valkey 8.1.12 pairs battle-tested stability with extended security support through March 2030 (whereas 9.2.0 is only nine days old). Regarding managed caching, AWS ElastiCache Serverless for Valkey charges $0.084/GB-hr ($61.32/GB-month US-East baseline, plus Mumbai premium) for data stored—far costlier than self-hosting Valkey 8.1.12 alongside the engine on the Execution Node ($0 incremental, sub-millisecond loopback latency).

Messaging (Valkey Streams vs NATS JetStream vs ZeroMQ) and Serialization (msgspec vs orjson vs Pydantic): ZeroMQ (pyzmq 27.3.0) lacks built-in durability and consumer-group ACKs; NATS JetStream (nats-py 2.17.0) is powerful for distributed fleets but adds another daemon for a solo operator. Because Valkey is already running, Valkey Streams (XADD MAXLEN ~ 100000 + XREADGROUP) handles durable cross-process messaging cleanly. For hot-path serialization, msgspec 0.22.0 decodes and validates typed JSON/MsgPack into C-backed msgspec.Struct(frozen=True, gc=False) objects faster than orjson decodes untyped dicts alone (cryptofeed's published benchmark clocks msgspec at 1.39M msg/sec vs 0.60M stdlib fallback), while orjson 3.13.0 anchors structlog JSON and deterministic OPT_SORT_KEYS audit hashing, and pydantic 2.14.4 governs config, market_rules.yaml, and external REST/Anthropic schemas.

### (c) Recommended Architecture and Decision

Deploy self-hosted valkey/valkey:8.1.12-alpine with hybrid persistence (appendonly yes, appendfsync everysec, aof-use-rdb-preamble yes, save 900 1 300 10, maxmemory 512mb, maxmemory-policy noeviction so halt keys can never be silently evicted), accessed via redis[hiredis]==8.2.0 (redis.asyncio.Redis(..., protocol=3)). On the hot path, use an in-process typed asyncio Event Bus with four bounded priority queues drained via strict priority preemption (mirroring NautilusTrader's live-node biased dispatch that processes execution commands ahead of market data):

- P0_CRITICAL (maxsize 1,024, never drop): KillSwitchEvent, RiskBreachEvent, FillEvent, OrderRejectEvent.
- P1_EXECUTION (maxsize 4,096, backpressure+warn): OrderIntent, OrderUpdateEvent, SessionPhaseEvent.
- P2_MARKET_DATA (maxsize 16,384, drop-oldest on overflow): TickEvent, BarCloseEvent (shedding stale ticks during 09:15 IST opening bursts).
- P3_TELEMETRY (maxsize 8,192, drop-newest): metrics/UI snapshots.

Isolate every subscriber callback inside explicit exception boundaries so a failing non-critical listener never aborts OMS dispatch, while promoting any unhandled P0/P1 handler failure straight into TRADING_HALTED.

### (d) NSE / SEBI 2026 and Operational Pitfalls

Three documented redis-py 8.x quirks matter in late 2026: DEFAULT_RESP_VERSION flipped to 3 in 8.0 (#4089, explicitly set protocol=3 for Valkey 8.1+ or protocol=2 behind legacy proxies); from_url() query parsing bug #4463 coerces ?decode_responses=False as truthy string "False" (always pass keyword arguments directly to Redis(...) instead of URL query strings); and #4431 affects asyncio.ConnectionPool deferred re-authentication (avoid live ACL password swaps without pool drain). Never rely on Valkey everysec AOF as the primary source of truth for TRADING_HALTED or order fills; PostgreSQL remains the ACID record.

### (e) Implementation and Verification Specification

Instrument TypedEventBus with queue-depth Prometheus gauges, dropped-tick counters, and dispatch latency histograms. Unit-test priority preemption (enqueue 100 TickEvents followed by 1 KillSwitchEvent and verify the kill switch dispatches first) and subscriber fault isolation.

### (f) Risks, Fallbacks and Evolution Path

Because Valkey speaks standard RESP2/RESP3, valkey-py (the Linux Foundation fork of redis-py) or Valkey GLIDE remain clean drop-in client fallbacks if redis-py ever diverges. Upgrading from Valkey 8.1.12 to Valkey 9.1.x/9.2.x (for HEXPIRE or forkless snapshots) is an in-place persistence-compatible swap.

---

## T7: Fail-Safe Kill Switch, Process Supervision, Graceful Shutdown and uvloop

### (a) Ecosystem and Version Landscape (Late November 2026)

ComponentLatest StableRelease DateVerified Min Python / PlatformRole in Phase 0systemdOS-native (Ubuntu 24.04/26.04, AL2023)OS-maintainedLinux hostOuter supervisor for Docker Compose + bounded restart capDocker Compose v2Compose Specification v2ActiveLinux hostContainer isolation, healthchecks, stop_grace_period: 35suvloop0.23.02026-09-30>=3.8 (cp38–cp315 + 3.14t/3.15t)Benchmarked opt-in flag; off by default in Phase 0Broker Kill SwitchesDhan /killswitch + Exit All; Upstox Kill SwitchLive 2026REST APIsOut-of-band emergency flatten/lockout

### (b) Options Evaluated and Engineering Trade-Offs

Supervision (systemd vs docker-compose restart vs supervisord): Putting restart: always on a trading container inside Docker Compose is dangerous: a crash immediately after an order call triggers an unbounded restart loop that can fire duplicate orders or trigger broker daily lockouts (FYERS blocks accounts for the entire trading day after exceeding per-minute limits more than 3 times). supervisord adds a redundant Python supervisor layer on Linux. Running docker compose under a systemd service unit with Restart=on-failure, StartLimitBurst=3, StartLimitIntervalSec=300, and ExecStopPost Telegram alerting—combined with Compose restart: "no" and stop_grace_period: 35s—provides crash-loop circuit breaking and unified journald logs.

uvloop 0.23.0 on Python 3.12/3.13/3.14: Although uvloop 0.23.0 (September 30, 2026) ships full Python 3.14, 3.15, and free-threaded wheels, disabling it by default is the safer SRE posture in Phase 0. At single-user NSE volumes (<10 OPS), broker network RTT (for example, Upstox's published <45 ms order execution and <100 ms non-order API latency targets) dwarfs stdlib asyncio loop overhead by orders of magnitude. While no confirmed late-2026 curl_cffi 0.17.0 + uvloop 0.23.0 defect was present in retrieved reports (and curl_cffi runs off-node on the Research Host regardless), kiteconnect's KiteTicker runs on Twisted rather than asyncio, asyncpg has historical sporadic ConnectionDoesNotExistError reports under uvloop, and an algorithmic-trading developer noted uvloop TLS overhead and sluggish upstream PR maintenance. Staying on stdlib asyncio keeps unit tests, SimClock, and production identical.

### (c) Recommended Architecture and Decision

Implement a tri-layer persisted TRADING_HALTED latch written simultaneously to (1) PostgreSQL system_state (recorded in the SHA-256 audit chain), (2) Valkey key tradeassist:halt, and (3) an fsync'd local sentinel file /var/lib/tradeassist/TRADING_HALTED via atomic os.replace. Every pre-trade risk check evaluates in-memory state, sentinel file, and Valkey fail-closed (any Valkey read error blocks order placement), and process startup checks all three stores—entering HALTED mode if any reports halted. Restarts never clear a halt; resuming requires an explicit operator CLI command (tradeassist resume --ack "<reason>" --reconciled) after 100% broker position/orderbook reconciliation.

Pair the kill switch with in-process async watchdogs monitoring event-loop lag (>250 ms warn, >1,000 ms halt), WebSocket tick silence during CTS (>15 s reconnect, >60 s halt entries), HTTP 429/error bursts, and Chrony NTP skew (>100 ms), plus an external host systemd timer probing http://127.0.0.1:8080/healthz every 15s. On SIGTERM/SIGINT, execute a deterministic 30-second graceful shutdown inside Docker's stop_grace_period: 35s:

1. Block new strategy entries and emit ShutdownEvent.
2. Cancel open entry orders (paced at <=8 OPS), leaving protective broker-side stop-loss orders intact unless explicitly flattening.
3. Await pending broker fill callbacks (up to 10s), flush audit transactions, and close WebSockets, asyncpg, Valkey, and the structlog QueueListener.
4. Exit 0.

### (d) NSE / SEBI 2026 and Operational Pitfalls

During the 15:15–15:20 IST CAS transition, NSE automatically cancels open stop-loss and iceberg orders on F&O-eligible stocks and forbids modification/cancellation of pre-15:15 orders. Shutdown and halt routines running inside that five-minute window must treat ORDER_ALREADY_CANCELLED / INVALID_ORDER_STATE broker responses idempotently rather than retrying into rate-limit errors.

### (e) Implementation and Verification Specification

Include chaos tests in CI verifying: (1) stopping Valkey mid-session forces the pre-trade gate to reject orders fail-closed; (2) sending SIGTERM to a running paper engine with open working orders cancels them, flushes Postgres, and exits 0 within 5 seconds; and (3) restarting with /var/lib/tradeassist/TRADING_HALTED present boots strictly in HALTED mode.

### (f) Risks, Fallbacks and Evolution Path

Because a host kernel panic or AWS AZ failure prevents local watchdogs from cancelling orders, every intraday entry fill MUST immediately place a broker-hosted server-side stop-loss limit (SL-L) order, backed by off-host Prometheus/Grafana Cloud dead-man's-switch Telegram paging within 60 seconds so the operator can intervene via mobile app or remote broker Kill Switch APIs.

---

## T8: Observability (Logging, Metrics, Tracing, Alerting and Error Tracking)

### (a) Ecosystem and Version Landscape (Late November 2026)

Tool / LibraryLatest StableRelease DatePricing / LicenseVerified Min Python / Footprintstructlog26.1.02026-06-06Apache-2.0 / MITUniversal py3*prometheus-client0.26.02026-07-29 (GH)Apache-2.0 / BSD-2Universal py3*opentelemetry-sdk1.45.22026-10-29Apache-2.0Universal py3*; heavy for single userGrafana Cloud Free TierSaaS (2026)Active$0 (10K metrics, 50 GB logs, 50 GB traces)Off-host dead-man's-switchPrometheus + AlertmanagerNative Telegram receiverActiveApache-2.0Deployed off-host on Research Nodesentry-sdk3.0.02026-11-23MITUniversal py3*; Sentry Free = 5K errors/mo, 1 userGlitchTipv6 (Feb 2026)Feb 2026MIT (self-hosted)512 MB–2 GB RAM (4 containers); Sentry SDK drop-inaiogram3.34.02026-11-22MITUniversal py3*; Nov 2026 fixed bot-token leak in network errors

### (b) Options Evaluated and Engineering Trade-Offs

Metrics (prometheus-client vs OpenTelemetry) & Tracing Necessity: opentelemetry-sdk 1.45.2 + OTel Collector + Tempo excels across multi-service distributed meshes, but adds unneeded CPU, RAM, and operational maintenance for a single-user two-node engine. prometheus-client 0.26.0 exposes low-overhead /metrics scraping with custom millisecond histogram buckets, while binding a monotonic UUIDv7 correlation_id through structlog.contextvars covers end-to-end tick-to-fill causality without distributed trace infrastructure.

Alerting Topology and Error Tracking: Hosting Prometheus/Alertmanager on the Execution Node blinds alerting whenever the Execution Node goes dark. Running Prometheus + Alertmanager on the Research Node (scraping Execution Node over Tailscale/private VPC) plus forwarding a heartbeat to Grafana Cloud Free Tier ($0: 10K metrics, 50 GB logs, 50 GB traces) delivers resilient off-host dead-man's-switch alerting. For exceptions, self-hosted Sentry requires 40+ containers and >=16 GB RAM, whereas self-hosted GlitchTip v6 runs in 512 MB–2 GB RAM across 4 containers (hosted free tier caps at 1,000 events/month). Sentry Cloud Free (5,000 errors/month, 1 user) paired with sentry-sdk==3.0.0 provides superior issue grouping and off-node availability at $0, while preserving zero-code migration to GlitchTip via a single DSN swap.

### (c) Recommended Architecture and Decision

Configure structlog 26.1.0 with merge_contextvars, an IST ISO-8601 (+05:30) + ts_ns timestamper, a deterministic secret-redaction processor, and orjson 3.13.0 JSON rendering dispatched through a bounded logging.handlers.QueueHandler (maxsize=10_000) + background QueueListener thread so I/O backpressure never blocks asyncio. Expose prometheus-client 0.26.0 millisecond histograms (tradeassist_tick_to_signal_seconds buckets [0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1]; tradeassist_broker_order_rtt_seconds buckets [0.01, 0.025, 0.05, 0.075, 0.1, 0.15, 0.25, 0.5, 1.0, 2.5, 5.0]) alongside gauges for tradeassist_halted, tradeassist_ws_last_tick_age_seconds, tradeassist_event_loop_lag_seconds, tradeassist_daily_pnl_paise, tradeassist_orders_per_second_current, and node_timex_offset_seconds. Route infrastructure alerts through Alertmanager's native telegram_configs using parse_mode: 'HTML' (preventing Telegram MarkdownV2 unescaped-character failures), and run an aiogram 3.34.0 operator bot for fill digests and emergency /halt.

### (d) NSE / SEBI 2026 and Operational Pitfalls

Never emit raw broker URLs or headers into logs or Sentry: Dhan WebSocket URLs embed ?token=ey... directly in query parameters, and Angel One REST headers carry X-PrivateKey and JWT Authorization. Configure sentry_sdk.init(send_default_pii=False, before_send=scrub_secrets) alongside structlog's redaction processor. Also pin aiogram>=3.34.0 to include the November 19, 2026 security fix (GHSA-52j5-qrwv-2vf2) preventing Telegram bot tokens from appearing in network exception tracebacks. Finally, group noisy warning alerts (group_interval: 1m, repeat_interval: 30m) to avoid Telegram rate throttling while keeping TRADING_HALTED unthrottled.

### (e) Implementation and Verification Specification

Deliver src/tradeassist/core/logging.py (in Production Code below) with unit tests verifying api_key, access_token, Bearer eyJ..., sk-ant-..., and ?token=... URLs render strictly as [REDACTED].

### (f) Risks, Fallbacks and Evolution Path

If error volume or data-residency preferences outgrow Sentry Cloud Free, deploy MIT-licensed GlitchTip v6 (4 containers, 512 MB RAM) on the Research Node and point TRADEASSIST_SENTRY_DSN at GlitchTip with zero code edits.

---

## T9: Security, Secrets Management, Token Encryption and EC2 Hardening

### (a) Ecosystem and Version Landscape (Late November 2026)

ComponentLatest StableRelease DatePricing / LicenseVerified Min Python / NotesAWS SSM Parameter StoreStandard SecureString (KMS)AWS Native$0 free (up to 10k params, 4 KB max)EC2 IAM Instance Profile auth; CloudTrail auditedAWS Secrets ManagerAWS NativeAWS Native$0.40/secret/mo + $0.05/10k calls64 KB max; managed Lambda rotationsops + agesops v3.12.2 / v3.13.3Mar–Fall 2026MPL-2.0 (age ver. not in excerpts)Encrypted files in Git for local dev/IaCcryptography50.0.2 (OpenSSL 4.0.3)2026-09-30Apache-2.0 / BSD-3>=3.9; 0 known CVEs in 50.0.x; AESGCMboto31.44.122026-11-25Apache-2.0Universal py3*gitleaks / betterleaksv8.30.1 / v1.9.0Mar 21 / Sep 29, 2026MITgitleaks maintenance mode; betterleaks by same authortrufflehogv3.99.x (3.99.9)Oct–Nov 2026AGPL-3.0Live verification; strong CI backstopdetect-secrets1.5.02024-05-06Apache-2.0Stale (>2.5 years) — reject

### (b) Options Evaluated and Engineering Trade-Offs

Secrets Storage & Diskless Injection: External password managers (1Password/Bitwarden CLI) introduce third-party SaaS outages and still require storing a bootstrap service token on EC2. AWS Secrets Manager ($0.40/secret/mo) justifies itself mainly for automated RDS password rotation—unhelpful for Indian broker OAuth tokens that SEBI mandates resetting daily via 2FA. AWS SSM Parameter Store Standard SecureString (KMS-encrypted) is free, scopes IAM access strictly by path (/tradeassist/prod/*), audits reads in CloudTrail, and authenticates via the EC2 Instance Profile with zero static AWS keys on disk.

Daily Token Encryption (Fernet vs AES-256-GCM): SEBI's April 2026 framework mandates daily 2FA login with tokens valid only until midnight/24 hours. AESGCM (cryptography 50.0.2) improves over Fernet (AES-128-CBC + HMAC) with 256-bit authenticated encryption and Associated Authenticated Data (AAD): binding AAD = f"{env}:{broker}:{trading_date_ist}".encode() cryptographically prevents a paper or previous-day token from decrypting inside today's prod session.

EC2 Hardening & Secret Scanning: Removing SSH port 22 completely in favor of AWS SSM Session Manager (paired with Tailscale for private Execution↔Research mesh traffic) eliminates public SSH exposure and records shell sessions. Enforce IMDSv2 (HttpTokens=required) to block SSRF credential theft. For containers, python:3.14-slim-bookworm avoids Alpine musl wheel incompatibilities across numba/polars/torch and includes tzdata and ca-certificates absent from bare Distroless, while hardening via multi-stage build-tool stripping, non-root UID 10001, read_only: true, cap_drop: [ALL], and no-new-privileges: true. For Git secret scanning, detect-secrets 1.5.0 has been stagnant since May 2024, while a late-2026 tooling audit notes gitleaks (v8.30.1, March 2026) entered maintenance mode after its creator launched MIT-licensed betterleaks (v1.9.0, September 2026, drop-in compatible with gitleaks:allow). Running gitleaks v8.30.1 (or betterleaks v1.9.0) locally in pre-commit plus TruffleHog v3.99.x in internal CI across commit ranges (backed by GitHub Push Protection) provides defense-in-depth without AGPL distribution obligations.

### (c) Recommended Architecture and Decision

Python containers fetch /tradeassist/{env}/* directly from AWS SSM Parameter Store into RAM via a custom pydantic-settings source (zero .env files on EBS disk, zero credentials in docker inspect environment variables). Sidecar databases (PostgreSQL 18.7, Valkey 8.1.12) receive passwords via a host systemd pre-start script that mounts a tmpfs RAM directory (/run/tradeassist-secrets, mode=0700, files 0400) bind-mounted read-only to /run/secrets (POSTGRES_PASSWORD_FILE=/run/secrets/pg_admin_password). Encrypt daily broker tokens at rest using AESGCM (cryptography 50.0.2) with a KMS/SSM-fetched 256-bit key, random 96-bit nonce, and env:broker:trading_date_ist AAD. Lock the AWS ap-south-1 Execution Node Security Group to zero inbound rules, enforce IMDSv2 (HttpPutResponseHopLimit=2 for containers), encrypt gp3 EBS volumes via KMS, and attach a decoupled Elastic IPv4.

### (d) NSE / SEBI 2026 and Operational Pitfalls

Because SEBI limits static IP modifications to at most once per calendar week, never bind broker whitelisting to an ephemeral EC2 public IP: decouple a dedicated AWS Elastic IP so host rebuilds or instance-size upgrades preserve the exact whitelisted IPv4 address instantaneously. Never place TOTP base32 secrets, broker PINs, or API secrets into Docker build ARGs or Compose environment: blocks.

### (e) Implementation and Verification Specification

Run an automated host audit (just security-audit) confirming: MetadataOptions.HttpTokens == "required", zero 0.0.0.0/0 inbound Security Group rules, zero .env files on host storage, non-root uid=10001 inside running containers, and clean gitleaks/trufflehog CI history scans.

### (f) Risks, Fallbacks and Evolution Path

If AWS SSM is temporarily unreachable at boot, fail closed rather than caching plaintext secrets to disk. For local laptop development without AWS IAM profiles, keep encrypted secrets.dev.enc.yaml managed via sops (v3.12.2+) + age, decrypted solely into ephemeral process environments.

---

## T10: Containerization, Docker Compose, CI/CD and Environment Isolation

### (a) Ecosystem and Version Landscape (Late November 2026)

ComponentLatest StableRelease DateKey Late-2026 Requirement / PitfallAstral uv Docker Imageghcr.io/astral-sh/uv:0.13.102026-11-24Pin exact patch tag; set UV_COMPILE_BYTECODE=1, UV_LINK_MODE=copyactions/checkoutv7.0.1 (GA Jun 18, 2026)Jun 2026+Refuses fork pull_request_target checkouts; pin commit SHAastral-sh/setup-uvv10.4.0 (1db35dd8...)Nov 2026No @v10 floating tag since v8.0.0! Must pin full patch or SHAGitHub Actions Ubuntu Runnerubuntu-24.04 / ubuntu-26.04Oct 2026 rolloutPin ubuntu-24.04 to avoid mid-migration ubuntu-latest driftDocker Composev2 (compose.yaml)ActiveHealthcheck condition: service_healthy, read_only, stop_grace_period

### (b) Options Evaluated and Engineering Trade-Offs

PyTorch 2.15.0 Linux x86-64 wheels alone exceed 538 MB compressed (and unpack to multiple gigabytes alongside sentence-transformers and transformers). Bundling ML dependencies into the Execution Node container bloats deploys, widens the CVE surface, and risks accidental model allocation on an 8 GiB execution box. A single multi-stage Dockerfile exposing separate execution and research targets via PEP 735 [dependency-groups] (uv sync --locked --no-dev --group execution vs --group research) guarantees lockfile parity while keeping the Execution image lean and completely PyTorch-free.

In GitHub Actions, Astral removed floating major/minor tags (@v8, @v10) from astral-sh/setup-uv starting in v8.0.0 to prevent supply-chain tag hijacking; workflows using @v10 fail immediately. Pinning astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d # v10.4.0 with enable-cache: auto and prune-cache: false complies with GitHub's 2026 SHA-pinning guidance.

Across the full Phase 0 foundation, aligning CPython 3.14 (EOL October 2030), PostgreSQL 18.7 (EOL November 2030), and Valkey 8.1.12 (extended security through March 2030) creates a synchronized four-year maintenance runway while avoiding brand-new .0 releases (PG 19.0, Valkey 9.2.0) and security-only Python branches. Combining this stack on a single AWS ap-south-1 t4g.large Execution Node (~$40/month including 40 GB gp3 EBS and static Elastic IPv4, per November 2026 Mumbai hosting analyses) or pairing it with Single-AZ RDS db.t4g.small (~$73/month subtotal before S3/egress) avoids the steep ~$122/month Multi-AZ RDS compute baseline.

### (c) Recommended Architecture and Decision

Build a five-gate GitHub Actions CI/CD pipeline on ubuntu-24.04:

- Gate 1 (Static & Security): ruff check, ruff format --check, mypy --strict -n auto, lint-imports, scripts/ast_guardrails.py, and secret scanning (gitleaks/trufflehog).
- Gate 2 (Unit, Property & Golden): Dual-version 3.13 + 3.14 runs executing pytest -m "not integration and not benchmark", Hypothesis OHLCV fuzzing, syrupy snapshots, and per-package branch coverage enforcement.
- Gate 3 (Integration): Ephemeral pgvector/pgvector:pg18 + valkey/valkey:8.1.12-alpine service containers executing alembic upgrade head, audit immutability assertions, and SimClock E2E paper replay.
- Gate 4 (Image Build & Purity Check): Build execution target and verify programmatically that torch, sentence_transformers, anthropic, curl_cffi, and pymupdf are completely absent from .venv.
- Gate 5 (NSE Market-Hours Deploy Freeze): Hard-block production deploys Monday–Friday 08:00–16:00 IST (plus any weekend special session in config/nse_calendar_overrides.yaml) unless invoked via workflow_dispatch with emergency_halt_override == "HALT_CONFIRMED".

Enforce five-layer dev / paper / prod isolation so accidental live orders are structurally impossible: LiveBrokerAdapter refuses instantiation unless env == "prod" AND live_trading_armed == "YES_LIVE_MONEY"; SEBI static-IP whitelisting physically blocks non-Execution-Node IPs at the broker firewall; IAM scopes /tradeassist/dev/*, /paper/*, and /prod/* strictly apart; AES-GCM AAD prevents cross-environment token decryption; and every boot posts an environment/SHA/halt banner to Telegram.

### (d) NSE / SEBI 2026 and Operational Pitfalls

Extend the 08:00–16:00 IST deploy freeze beyond weekdays by reading config/nse_calendar_overrides.yaml in the workflow check so special weekend Muhurat or Union Budget sessions (such as Sunday, November 8, 2026) cannot suffer accidental mid-session restarts. Pin ubuntu-24.04 rather than ubuntu-latest while GitHub migrates ubuntu-latest to Ubuntu 26.04.

### (e) Implementation and Verification Specification

Adopt the production Dockerfile, docker-compose.exec.yml, and .github/workflows/ci-cd.yml supplied in the Production Code section below.

### (f) Risks, Fallbacks and Evolution Path

Once live strategies launch in Phase 2+, add a shadow-paper container on the Research Node running identical release digests against live feeds with PaperBrokerGateway for one full trading session before promoting the signed digest to the Execution Node after 16:15 IST.

---

## T11: Testing Strategy, Property-Based Fuzzing, Mocking, Snapshots and Coverage

### (a) Ecosystem and Version Landscape (Late November 2026)

LibraryLatest StableRelease DateVerified Min PythonPhase 0 Rolepytest9.2.02026-10-27Universal py3*Test runnerpytest-asyncio1.5.02026-11-12Universal py3* (event_loop removed in 1.0)Async tests (asyncio_mode = "auto")anyio4.16.02026-11-01Universal py3*Omitted (pure asyncio codebase)hypothesis6.170.172026-11-19>=3.11 (3.11–3.15 + t)Property-based OHLCV, tick & risk fuzzingtime-machine3.6.02026-10-25>=3.11 (3.11–3.15 + t)C-level clock patching for 3rd-party libsfreezegun1.5.52025-08-09Universal py3*Reject (misses C extensions, slower)respx0.23.12026-04-08>=3.8 (3.8–3.14)Selected for mocking httpx 0.28.1 REST clientspytest-httpx0.36.22026*Universal py3*Alternative; less expressive route matchingtestcontainers4.15.02026-07-24Universal py3*Local dev Postgres/Valkey integration harnesssyrupy7.0.32026-11-21Universal py3*Selected for golden-file broker & ledger snapshotsinline-snapshot0.37.02026-11-17Universal py3*Optional for small inline dictspytest-benchmark5.3.12026-10-31>=3.10 (3.10–3.15, pytest 9.2 ok)Hot-path microbenchmarkscoverage / pytest-cov7.17.5 / 7.1.0Nov 23 / Mar 21, 2026Universal py3*Branch coverage + per-package CI scriptalembic-verify1.0.32026-11-04>=3.10 (3.10–3.15)Migration-to-ORM schema parity checks

### (b) Options Evaluated and Engineering Trade-Offs

Because TradeAssist targets stdlib asyncio exclusively, pytest-asyncio 1.5.0 configured with asyncio_mode = "auto" and asyncio_default_fixture_loop_scope = "function" removes decorator boilerplate and enforces per-test loop isolation (using explicit loop_scope="session" only on shared integration pools; note v1.0 removed the deprecated event_loop fixture). For time control, domain/OMS/scheduler tests inject SimClock directly, while tests covering RealClock, JWT expiry, or third-party loggers use time-machine 3.6.0—which patches C-level clock_gettime directly across CPython 3.11–3.15 rather than pure-Python monkeypatching in freezegun 1.5.5.

For HTTP mocking, respx 0.23.1 cleanly intercepts httpx 0.28.1 (used for broker REST and Telegram adapters) with expressive URL, header, and JSON matchers. Neither respx nor pytest-httpx can mock curl_cffi 0.17.0, because curl_cffi executes inside native libcurl-impersonate via CFFI. Wrap curl_cffi.requests.AsyncSession behind a thin AsyncHttpClient Protocol and inject a deterministic FixtureHttpClient replaying recorded NSE JSON fixtures in unit tests, reserving monkeypatch strictly for the thin wrapper itself. Support both testcontainers 4.15.0 (local developer integration runs) and GitHub Actions services: (fast CI runs without Docker-in-Docker) through one fixture reading TEST_DATABASE_URL when set and booting PostgresContainer("pgvector/pgvector:pg18") otherwise. Finally, syrupy 7.0.3 stores multi-kilobyte broker payload and instrument-normalization golden files cleanly in .ambr files rather than bloating test source like inline-snapshot.

### (c) Recommended Architecture and Decision

Structure tests into four tiers: (1) fast unit + Hypothesis 6.170.17 @st.composite NSE OHLCV strategies (enforcing low <= min(open, close) <= max(open, close) <= high, NSE/CMTR/67133 tick alignment, monotonic IST timestamps, zero-volume circuit-freeze bars O==H==L==C, and gap-open edge cases) + respx REST mocks; (2) syrupy 7.0.3 golden snapshots locking broker scrip-master normalization (including Angel One ×100 tick scaling) and statutory charge breakdowns; (3) real PostgreSQL 18 + pgvector 0.8.7 + Valkey 8.1.12 integration tests (alembic-verify, hash-chain tamper rejection, halfvec iterative scans, SimClock paper-session replays); and (4) dedicated non-xdist pytest-benchmark 5.3.1 microbenchmarks guarding hot-path latency budgets (msgspec decode, risk gate, Numba kernels).

### (d) NSE / SEBI 2026 and Operational Pitfalls

Always pass --benchmark-disable in default addopts (avoiding PytestBenchmarkWarning and xdist conflicts). Because pytest-cov --cov-fail-under enforces only a single repo-wide percentage, pair coverage 7.17.5 JSON output with scripts/check_pkg_coverage.py to enforce per-package branch coverage thresholds: ≥95% on tradeassist.domain.risk, domain.oms, domain.money, and core.clock; ≥85% on adapters, infrastructure.audit, and infrastructure.instruments; and ≥80% repository-wide.

### (e) Implementation and Verification Specification

Configure [tool.pytest.ini_options] and [tool.coverage.*] in pyproject.toml with filterwarnings = ["error"] so unawaited coroutines (RuntimeWarning) fail CI immediately.

### (f) Risks, Fallbacks and Evolution Path

Once broker credentials are provisioned in Phase 1, schedule a nightly 16:30 IST read-only contract smoke test against live broker scrip-master and profile/margin endpoints to detect silent schema drift before the next 08:00 IST refresh.

---

## T12: AI Coding Agent Context (CLAUDE.md, AGENTS.md and .cursorrules)

### (a) Ecosystem Landscape (Late November 2026)

AI coding-agent configuration converged in 2026 around AGENTS.md as the cross-tool standard (stewarded by the Linux Foundation's Agentic AI Foundation, MIT-licensed, adopted across >60,000 open-source repositories) alongside CLAUDE.md for Claude Code. Codex (32 KiB default project_doc_max_bytes), GitHub Copilot, OpenCode, Cursor, Gemini CLI, and Claude Code v2.1.277+ all read AGENTS.md—with one crucial caveat: by default, Claude Code v2.1.277+ loads AGENTS.md only when no CLAUDE.md exists in the working tree unless CLAUDE.md explicitly imports @AGENTS.md. Meanwhile, Anthropic's 2026 engineering guidance enforces a strict boundary between non-deterministic prose (CLAUDE.md, on-demand skills) and deterministic harness controls (.claude/settings.json PreToolUse/Stop hooks, permission deny rules, Ruff, mypy, and pre-commit).

### (b) Options Evaluated and Engineering Trade-Offs

Anthropic's documentation targets keeping CLAUDE.md under 200 lines (and since Claude Code 2.1.309, subdirectory CLAUDE.md files truncate at 40,000 characters on 200K windows). Although an independent November 2026 developer experiment on Opus 5.5 and Sonnet 5.5 (54 runs, 313 functions) and a May 2026 study by Damon McMillan (1,650 sessions) found that longer root files primarily increase token cost rather than directly degrading adherence, industry studies (GitClear 2026, DORA 2025, and Unblocked's analysis) warn that sprawling or duplicated instruction files (CLAUDE.md + AGENTS.md + .cursorrules) suffer rapid rules-file rot because prose has no compiler.

### (c) Recommended Architecture and Decision

Maintain one canonical root AGENTS.md (~110–150 lines) containing universal verification commands, architecture layers, and NSE domain invariants, paired with a thin root CLAUDE.md importing @AGENTS.md and pointing to on-demand runbooks in docs/runbooks/ and .claude/skills/. Drop .cursorrules entirely to eliminate multi-file drift. Encode every zero-exception boundary deterministically in .claude/settings.json (permissions.deny blocking reads of .env*/*secrets*, Stop hook running ruff + ast_guardrails.py) rather than relying on prose alone, and pair every prohibition with its exact replacement.

### (d) NSE / SEBI 2026 and Operational Pitfalls

Coding agents routinely fall back on stale pre-2026 priors: assuming NSE cash closes at 15:30 IST for all stocks (missing the August 3, 2026 15:15 IST F&O CAS cutoff), assuming flat ₹0.05 ticks (missing NSE/CMTR/67133), generating MARKET orders (illegal via API under NSE/MSD/67753), relying on Polars lazy join row order (broken in Polars 2.0), importing PyYAML (yaml) instead of ruamel.yaml, or using floating @v10 on astral-sh/setup-uv. Documenting these exact six positive replacements concisely in CLAUDE.md eliminates repetitive rework.

### (e) Implementation and Verification Specification

Commit the lean CLAUDE.md skeleton (provided in the Production Code section) plus .claude/settings.json hooks, and prune stale lines monthly using /doctor.

### (f) Risks, Fallbacks and Evolution Path

When broker adapters and RAG ingestion expand in Phases 1–2, add scoped subtree CLAUDE.md files (e.g., src/tradeassist/adapters/brokers/CLAUDE.md) that supplement—never contradict—the root file.

---

## T13: Reference Architectures and Indian Open-Source Ecosystem

### (a) Ecosystem and Version Landscape (Late November 2026)

ProjectLatest Version (Late Nov 2026)Release DateLicenseCore StackPhase 0 VerdictNautilusTrader1.231.0 (Cython v1) / 2.0.0rc9 (Rust v2)Aug 2 / Nov 10, 2026LGPL-3.0Rust + PyO3 (v2); Py 3.13–3.15Borrow patterns; DO NOT embedQuantConnect LEANActive rollingNov 2026Apache-2.0C#/.NET + PythonNETReject (C# weight, no NSE brokers)vectorbt (OSS)1.2.1 (0.28.5 Mar 2026)2026*OSS + Pro tier*NumPy / NumbaOptional research inspiration onlyzipline-reloaded3.2.12026-10-25Apache-2.0Pandas / bcolz; Py 3.11–3.14Reject (batch daily, no live NSE)backtrader1.9.78.1232023-04-19Verify upstream*Legacy sync PythonReject (inactive upstream, Py 3.12+ breaks)freqtrade2026.102026-10-30GPL-3.0Python + CCXT (crypto, Py 3.14 ok)Borrow Telegram/dry-run UX onlyhummingbotActive rollingNov 2026Apache-2.0Python/Cython (crypto MM)Reject (crypto L2 market making)OpenAlgoActive (35–38 Indian brokers)Nov 2026AGPL-3.0 core / MIT SDKsPython 3.12+ (uv), Flask+ReactReference / Optional sidecar onlynse (NseIndiaApi)5.2.02026-11-18Open Source*Python NSE API clientCandidate for Research Nodejugaad-data0.37.02026-10-22Open Source*NSE bhavcopy + niftyindicesOptional Research EOD backfillnsepython2.1012026-10-07Open Source*curl_cffi (chrome124)Endpoint reference onlynsetools2.0.12025-03-17Open Source*Legacy NSE wrapperReject (stagnant >18 months)

### (b) Options Evaluated and Engineering Trade-Offs

NautilusTrader Viability for NSE Cash Equities: NautilusTrader is the premier open-source trading engine in 2026 (31.6k GitHub stars, Rust + PyO3 v2 reporting ~3x message throughput over Cython v1 in Nautech's RFC, nanosecond deterministic replay, and research-to-live parity). Community efforts such as nautilus-fyers confirm that wrapping an Indian broker inside LiveMarketDataClient/LiveExecutionClient is achievable. Nevertheless, embedding NautilusTrader as TradeAssist's core in late November 2026 is premature for three reasons: (1) the legacy v1 Cython line (1.231.0) is entering freeze (roughly three months of security-only backports post-cutover) while v2 (2.0.0rc9, November 10, 2026) explicitly warns of breaking API changes across bi-weekly release candidates; (2) zero Indian brokers have first-party adapters, forcing a solo developer to maintain custom Rust/PyO3 adapter glue while simultaneously adapting to rapid SEBI/CAS circular revisions; and (3) NautilusTrader's own architectural profile notes that single-venue workflows without cross-venue HFT arbitrage incur complexity disproportionate to benefit compared to a leaner native core.

OpenAlgo and Indian Unofficial NSE Libraries: OpenAlgo (marketcalls/openalgo) bridges 35–38 Indian brokers via a unified REST/WebSocket server on Python 3.12+ (uv) with MIT-licensed client SDKs and an AGPL-3.0 Flask server core. Placing OpenAlgo on TradeAssist's hot path introduces an extra synchronous Flask HTTP hop, opaque retry semantics, and another stateful server to supervise; instead, study OpenAlgo's open-source broker modules as a living schema/error-code reference while implementing thin native httpx + websockets adapters. For off-hot-path Research Node NSE data, nsetools 2.0.1 is dormant since March 2025, and nsepython 2.101—though useful as a reference for NSE's migrated endpoints (/api/market-data-pre-open?key=FO and /api/NextApi/apiClient/GetQuoteApi) and curl_cffi chrome124 warm-up flow—uses wildcard imports and mutable global sessions unsuitable for production code. nse (BennyThadikaran/NseIndiaApi 5.2.0, November 18, 2026) and jugaad-data 0.37.0 (October 22, 2026) are the cleanest actively maintained Research Node utilities.

### (c) Recommended Architecture and Decision

Build a bespoke, modular hexagonal asyncio trading engine that synthesizes proven patterns without external framework impedance: borrow NautilusTrader's Clock (RealClock/SimClock), fixed-point Paise types, priority-preempting event dispatch, and startup broker reconciliation; borrow Freqtrade's explicit dry-run isolation and Telegram operator UX; and use nse 5.2.0 / jugaad-data 0.37.0 or a minimal curl_cffi 0.17.0 client strictly on the Research Node.

### (d) NSE / SEBI 2026 and Operational Pitfalls

Track AGPL-3.0 licensing boundaries early if TradeAssist could ever expand beyond single-user personal trading: OpenAlgo Core, PyMuPDF 2.2 (AGPL/commercial), Redis 8 (under its AGPL option), and TruffleHog (v3.99.x) carry AGPL network-copyleft triggers if modified and hosted for external users. Keeping OpenAlgo and Redis 8 off the execution stack (using BSD-3 Valkey and native adapters) ensures the entire execution core remains permissively licensed, while private single-user Research Node usage of PyMuPDF 2.2 and CI-only TruffleHog incurs zero redistribution exposure.

### (e) Implementation and Verification Specification

Define BrokerGateway (Protocol) with async methods place_limit_order, place_sl_limit_order, modify_order, cancel_order, get_orderbook, get_positions, get_funds, download_instrument_master, and trigger_kill_switch. Deliver PaperBrokerGateway in Phase 0 (validated against SimClock and 2026 statutory charges + slippage), followed by primary live broker adapters in Phase 1.

### (f) Risks, Fallbacks and Evolution Path

Revisit NautilusTrader 2.x only if TradeAssist expands in 2027+ into multi-venue NSE/BSE/MCX sub-millisecond market making or cross-exchange derivatives arbitrage after NautilusTrader 2.1+ stabilizes its Rust/Python adapter surface.

---

## Final Architectural Decision Register

IDDomainDecisionAlternatives RejectedPrimary Rationale (Late Nov 2026)ADR-001Python RuntimeCPython 3.14 (standard GIL); CI matrix 3.13 + 3.143.12 (security-only), 3.15 (7 wks old), 3.14t free-threadedBugfix through Oct 2027 (EOL Oct 2030); full wheels (numba 0.68.1, polars 2.2, torch 2.15, asyncpg 0.32); avoids 3.14t 5–10% single-thread slowdown.ADR-002Packaging & Tasksuv 0.13.10 + just 1.59.0Poetry 2.5.2, PDM 2.29.7, make, nox, poeUniversal lockfile, PEP 735 groups, fast Docker builds, zero-Python-env orchestration across Docker/SSM/DB.ADR-003Lint, Typing & Archruff 0.17.6 + mypy 2.4.1 (--strict + pydantic.mypy) + import-linter 2.17 + custom AST hooksty (0.0.x beta), basedpyright (no pydantic plugin), PyTestArchParallel mypy 2.4 (-n auto) preserves pydantic.mypy + SQLAlchemy 2.1 safety; Pyrefly 1.5 optional IDE LSP; AST hooks ban datetime.now() & MARKET.ADR-004Config & Market Rulespydantic-settings 2.16.3 + ruamel.yaml 0.19.1 (YAML 1.2) time-versioned market_rules.yamlPyYAML 6.0.4 (YAML 1.1 sexagesimal trap), strictyaml (2023 stale)Eliminates 15:15 -> 915 YAML 1.1 corruption; enforces contiguous historical and post-Aug 2026 CAS rules.ADR-005Money & PricesInteger Paise (int64) on hot path + Decimal for statutory tax + float64 in analytical indicatorsfloat64 in OMS, Decimal everywhereExact modulo tick validation across NSE/CMTR/67133 bands, zero float drift, native Numba/Arrow compatibility.ADR-006Time, Clock & CalendarInjectable Clock (RealClock/SimClock) + stdlib zoneinfo + custom AsyncScheduler + pandas_market_calendars 5.6.1 (NSE) + local overrides + Chrony 169.254.169.123exchange_calendars (no XNSE), APScheduler (4.x alpha, wall-clock bound), pendulumDeterministic backtest-to-live replay parity; covers weekend Muhurat sessions (2026-11-08) & sub-ms AWS NTP.ADR-007Instrument MasterCanonical (isin, exchange, segment) model refreshed daily 08:00 IST (FYERS JSON + Dhan CSV + NSE fo_mktlots/sec_list)Broker-token PK, Kite-only CSV (no ISIN)Survives corporate renames, hard-blocks BE/BZ T2T stocks for MIS, tracks is_cas_eligible for 15:15 cutoffs.ADR-008Relational DB & VectorPostgreSQL 18.7 (self-managed Exec Node + separate Research Node with pgvector 0.8.7 halfvec(1024) HNSW) + SQLAlchemy 2.1.9[asyncio] + asyncpg 0.32.0 + alembic 1.20.1PG 19.0 (9 days old), TimescaleDB (TSL), psycopg3 (pgvector 0.5.1 leak), Multi-AZ RDS (~$122+/mo)EOL Nov 2030; halfvec cuts 1M vector footprint 48% (8.51→4.41 GiB); keeps HNSW builds off Execution Node.ADR-009Audit & Data LakePG SHA-256 hash-chained audit.event_log -> daily S3 Object Lock (COMPLIANCE, 5-yr); Parquet ZSTD + DuckDB 2.0.1 + Polars 2.2.0 lakeUnhashed DB logs, ArcticDB (BSL), ClickHouse/QuestDB daemonsMeets SEBI 5-yr tamper-evident retention (9.3 GiB S3 Parquet); 5-yr 1m OHLCV fits in 0.87 GiB with zero extra daemons.ADR-010State, Bus & SerdeSelf-hosted Valkey 8.1.12 (redis[hiredis]==8.2.0, RESP3) + in-process priority-preempting TypedEventBus + msgspec 0.22.0 / orjson 3.13.0 / pydantic 2.14.4Redis 8 (AGPL/SSPL), Dragonfly (DSAL), ElastiCache Serverless ($61/GB-mo), NATS/ZeroMQBSD-3 permissive, ext. security to Mar 2030, microsecond in-process dispatch, zero extra broker daemons.ADR-011Resilience & LoopTri-layer TRADING_HALTED (PG + Valkey + fsync file) + systemd-bounded Compose (StartLimitBurst=3) + stdlib asyncio (no default uvloop)Docker restart: always, supervisord, default uvloopPrevents crash-loop order storms; avoids uvloop/asyncpg edge cases at <10 OPS.ADR-012Observabilitystructlog 26.1.0 (orjson, IST, redaction, QueueHandler) + prometheus-client 0.26.0 + off-host Prometheus/Alertmanager (HTML Telegram) + Grafana Cloud Free + Sentry Cloud Free (sentry-sdk 3.0.0)OTel distributed tracing, self-hosted Sentry (16 GB RAM)Non-blocking logging, $0 off-host dead-man's-switch, 1-line DSN swap to GlitchTip later.ADR-013Security & CI/CDAWS SSM Parameter Store (SecureString KMS) -> in-RAM / tmpfs + AESGCM (cryptography 50.0.2) AAD tokens + SSM Session Mgr (no SSH) + multi-target uv Dockerfile + CI market-hours deploy block (08:00–16:00 IST)Plaintext .env on disk, Secrets Manager, SSH port 22, Alpine musl, floating @v10 action tagsZero disk secrets, $0 SSM cost, verified zero-torch execution image, SEBI static Elastic IP decoupled from EC2.ADR-014Engine ArchitectureCustom hexagonal asyncio engine borrowing NautilusTrader patterns + native async broker adaptersEmbedding NautilusTrader (v2 RC churn, no NSE adapters), OpenAlgo on hot path (AGPL Flask hop), BacktraderMaximum agility for SEBI/CAS rules, zero framework impedance, 100% permissive-licensed execution core.

## Pinned Dependency List by Group (Verified Late November 2026)

All dependencies below are structured for PEP 735 [dependency-groups] and [project.dependencies] under uv 0.13.10. Entries marked with * indicate that the exact Requires-Python string or exact upload day was not printed verbatim in the retrieved PyPI summary excerpt (verified wheel compatibility or release window is shown).

**Core Dependencies ([project.dependencies] — Shared Across Execution and Research)**

PackagePin (==)Release DateMin Python (Verified)Purposepydantic==2.14.42026-11-19>=3.10Strict domain schemas, config & API validationpydantic-settings==2.16.32026-11-13Aligns with Pydantic v2 (>=3.10)*Typed settings + AWS SSM sourceruamel.yaml==0.19.12026-01-02Universal py3 wheel*YAML 1.2 safe loading of market_rules.yamlmsgspec==0.22.02026-09-29>=3.10 (3.10–3.15)Hot-path Struct validation + MsgPack/JSONorjson==3.13.02026-10-07>=3.10 (3.10–3.15)structlog JSON + OPT_SORT_KEYS audit hashingpolars==2.2.02026-11-24>=3.11 (3.11–3.14)Vectorized OHLCV, bar aggregation & Parquetnumpy==2.5.52026-11-15cp312–cp315 wheels verified*Numerical arrays & Numba interopnumba==0.68.12026-10-27>=3.10 (3.10–3.15)JIT-compiled hot indicator & simulation kernelssqlalchemy[asyncio]==2.1.92026-11-16>=3.11 ([asyncio] required!)Async ORM/Core (greenlet explicit in 2.1+)asyncpg==0.32.02026-10-06cp313–cp315 wheels verified*Primary async PostgreSQL 18 driveralembic==1.20.12026-10-21Universal py3 wheel*Schema migrationsredis[hiredis]==8.2.02026-11-23>=3.11Async Valkey 8.1 client (RESP3 + C parser)httpx==0.28.12024-12-06>=3.8 (pure py, 3.10–3.14 ok)Async broker REST & Telegram HTTP clienttenacity==9.2.12026-10-07Universal py3 wheel*Bounded jittered retries for transient I/Ocryptography==50.0.22026-09-30>=3.9 (3.9–3.15)AESGCM daily broker token encryptionstructlog==26.1.02026-06-06Universal py3 wheel*Structured JSON logging + contextvarsprometheus-client==0.26.02026-07-29 (GH)Universal py3 wheel*/metrics counters, gauges & ms histogramssentry-sdk==3.0.02026-11-23Universal py3 wheel*Error tracking (Sentry Cloud / GlitchTip DSN)boto3==1.44.122026-11-25Universal py3 wheel*AWS SSM Parameter Store & S3 Object Lock uploadstzdata>=2026.32026Universal py3 wheelGuaranteed IANA Asia/Kolkata DB in slim images

**Execution Group ([dependency-groups].execution — Static-IP Execution Node Only, Zero PyTorch)**

PackagePin (==)Release DateMin Python (Verified)Purposefastapi==0.165.02026-11-18Universal py3 wheel*Internal /healthz, /metrics, halt control planeuvicorn==0.54.02026-09-24Universal py3 wheel*ASGI server for internal control/health endpointsaiogram==3.34.02026-11-22Universal py3 wheel*Interactive Telegram fill alerts & /halt kill switchdhanhq (or chosen broker)==2.3.02026-10-08Universal py3 wheel*Optional primary broker SDK (alts: kiteconnect==5.2.2, upstox-python-sdk==2.31.0, fyers-apiv3==3.3.0)

**Research Group ([dependency-groups].research — Dynamic-IP Research Node Only)**

PackagePin (==)Release DateMin Python (Verified)Purposeduckdb==2.0.12026-11-20>=3.11.0In-process SQL analytics over Parquet laketorch==2.15.02026-10-28>=3.11 (CPU wheel on non-GPU)Local embedding inference runtimesentence-transformers==6.3.02026-11-11>=3.11 (per 6.1.0 snapshot)*Local BAAI/bge-large-en-v1.5 (1024-dim) embeddingspgvector==0.5.12026-10-08>=3.10SQLAlchemy/asyncpg HALFVEC(1024) bindingsanthropic==2.14.02026-11-24>=3.10 (3.10–3.14)Off-hot-path Claude API (API v2 2026-10-21)curl-cffi==0.17.02026-10-25>=3.10 (3.10–3.14)TLS/JA3 browser impersonation for NSE archives/filingspandas-market-calendars==5.6.12026-11-13pandas>=2.3 (Py 3.15 ok)Historical NSE calendar baseline (PR #479)pymupdf==2.22026-11-25>=3.11 (2.x wheels)NSE corporate filing PDF extraction (AGPL — private research only)nse==5.2.02026-11-18Universal py3 wheel*Unofficial NSE India corporate announcements/reference data

**Dev and Test Group ([dependency-groups].dev — Never Installed in Production Containers)**

PackagePin (==)Release DateMin Python (Verified)Purposeruff==0.17.62026-11-19Binary (py3-none)Linter & formattermypy==2.4.12026-10-28>=3.10Blocking --strict static type gate (pydantic.mypy)pyrefly (optional IDE)==1.5.02026-11-19Binary (py3-none)Fast local IDE LSP (advisory)import-linter==2.172026-11-18>=3.8 (2.0 meta)*Hexagonal & execution-isolation architecture contractspre-commit==4.7.02026-10-12Universal py3 wheel*Git hook orchestration (pair with pre-commit-uv==4.4.3)pytest==9.2.02026-10-27Universal py3 wheel*Test runnerpytest-asyncio==1.5.02026-11-12Universal py3 wheel*Async test runner (asyncio_mode = "auto")pytest-cov / coverage==7.1.0 / ==7.17.5Mar 21 / Nov 23, 2026Universal py3 wheel*Branch coverage + per-package threshold enforcementhypothesis==6.170.172026-11-19>=3.11 (3.11–3.15)Property-based OHLCV & risk fuzzingtime-machine==3.6.02026-10-25>=3.11 (3.11–3.15)C-level clock travel for 3rd-party testsrespx==0.23.12026-04-08>=3.8 (3.8–3.14)httpx route mockingsyrupy==7.0.32026-11-21Universal py3 wheel*Golden-file snapshot testingtestcontainers==4.15.02026-07-24Universal py3 wheel*Local Postgres 18 + Valkey integration harnesspytest-benchmark==5.3.12026-10-31>=3.10 (3.10–3.15)Hot-path microbenchmark assertionsalembic-verify==1.0.32026-11-04>=3.10Automated migration schema parity checks

---

## Ready-to-Use Production Code and Configuration Files

### 1. pyproject.toml

```toml
[build-system]
requires = ["uv_build==0.13.10"]
build-backend = "uv_build"

[project]
name = "nse-alpha-engine"
version = "0.1.0"
description = "TradeAssist — Single-user asyncio intraday NSE cash equities trading engine"
requires-python = ">=3.13,<3.15"
dependencies = [
    "alembic==1.20.1",
    "asyncpg==0.32.0",
    "boto3==1.44.12",
    "cryptography==50.0.2",
    "httpx==0.28.1",
    "msgspec==0.22.0",
    "numba==0.68.1",
    "numpy==2.5.5",
    "orjson==3.13.0",
    "polars==2.2.0",
    "prometheus-client==0.26.0",
    "pydantic==2.14.4",
    "pydantic-settings==2.16.3",
    "redis[hiredis]==8.2.0",
    "ruamel.yaml==0.19.1",
    "sentry-sdk==3.0.0",
    "sqlalchemy[asyncio]==2.1.9",
    "structlog==26.1.0",
    "tenacity==9.2.1",
    "tzdata>=2026.3",
]

[dependency-groups]
execution = [
    "aiogram==3.34.0",
    "dhanhq==2.3.0",
    "fastapi==0.165.0",
    "uvicorn==0.54.0",
]
research = [
    "anthropic==2.14.0",
    "curl-cffi==0.17.0",
    "duckdb==2.0.1",
    "nse==5.2.0",
    "pandas-market-calendars==5.6.1",
    "pgvector==0.5.1",
    "pymupdf==2.2",
    "sentence-transformers==6.3.0",
    "torch==2.15.0",
]
dev = [
    "alembic-verify==1.0.3",
    "coverage==7.17.5",
    "hypothesis==6.170.17",
    "import-linter==2.17",
    "mypy==2.4.1",
    "pre-commit==4.7.0",
    "pytest==9.2.0",
    "pytest-asyncio==1.5.0",
    "pytest-benchmark==5.3.1",
    "pytest-cov==7.1.0",
    "respx==0.23.1",
    "ruff==0.17.6",
    "syrupy==7.0.3",
    "testcontainers==4.15.0",
    "time-machine==3.6.0",
]

[tool.uv]
default-groups = ["dev", "execution"]
required-version = "==0.13.10"

[tool.ruff]
target-version = "py314"
line-length = 100
src = ["src", "tests"]

[tool.ruff.lint]
select = [
    "E", "F", "W", "I", "UP", "B", "SIM", "ASYNC",
    "DTZ", "TD", "FIX", "S", "TID", "RUF", "PERF", "PIE", "PT",
]
ignore = ["TD002", "TD003"]

[tool.ruff.lint.per-file-ignores]
"tests/**/*.py" = ["S101", "S105", "S106", "DTZ"]

[tool.ruff.lint.flake8-tidy-imports.banned-api]
"yaml".msg = "PyYAML implements YAML 1.1 (sexagesimal HH:MM bug). Use ruamel.yaml (YAML 1.2)."
"requests".msg = "Blocking HTTP client banned; use httpx.AsyncClient (or curl_cffi on Research Node)."
"time.sleep".msg = "Blocking sleep banned; use await clock.sleep()."

[tool.mypy]
python_version = "3.14"
strict = true
plugins = ["pydantic.mypy"]
warn_unreachable = true
warn_unused_ignores = true
disallow_any_explicit = false
mypy_path = "src"

[tool.pydantic-mypy]
init_forbid_extra = true
init_typed = true
warn_required_dynamic_aliases = true

[tool.importlinter]
root_package = "tradeassist"

[[tool.importlinter.contracts]]
name = "Hexagonal architecture layers"
type = "layers"
layers = [
    "tradeassist.apps",
    "tradeassist.adapters",
    "tradeassist.infrastructure",
    "tradeassist.application",
    "tradeassist.domain",
    "tradeassist.core",
]

[[tool.importlinter.contracts]]
name = "Execution plane never imports research or ML dependencies"
type = "forbidden"
source_modules = [
    "tradeassist.apps.execution",
    "tradeassist.domain",
    "tradeassist.application",
]
forbidden_modules = [
    "tradeassist.research",
    "torch",
    "sentence_transformers",
    "anthropic",
    "curl_cffi",
    "pymupdf",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
addopts = "--strict-markers --strict-config --benchmark-disable"
filterwarnings = ["error"]
markers = [
    "integration: requires Postgres 18 and Valkey 8.1 containers",
    "benchmark: hot-path microbenchmarks",
]

[tool.coverage.run]
branch = true
source = ["src/tradeassist"]

[tool.coverage.report]
show_missing = true
skip_covered = false
```

### 2. Time-Versioned config/market_rules.yaml and Validator (src/tradeassist/config/market_rules.py)

```yaml
# config/market_rules.yaml (YAML 1.2 — parsed strictly via ruamel.yaml safe loader)
schema_version: 1
versions:
  - id: nse_eq_2025_tick_bands
    effective_from: 2025-04-15
    effective_to: 2026-03-31
    notes: "NSE/CMTR/67133 price-banded tick sizes; pre-SEBI-mandatory-algo, pre-CAS."
    sessions_ist:
      pre_open_start: "09:00"
      pre_open_end: "09:15"
      cts_open: "09:15"
      cts_close_fo_stocks: "15:30"
      cts_close_non_fo_stocks: "15:30"
      cas_enabled: false
      cas_start: null
      cas_end: null
      fo_derivatives_close: "15:30"
      intraday_squareoff_fo_stocks: "15:18"
      intraday_squareoff_non_fo_stocks: "15:18"
    sebi_algo:
      max_client_ops: 8
      static_ip_required: false
      allow_unprotected_market_orders: false
    tick_bands_paise:
      - { max_price_paise: 24999, tick_paise: 1 }
      - { max_price_paise: 100000, tick_paise: 5 }
      - { max_price_paise: 500000, tick_paise: 10 }
      - { max_price_paise: 1000000, tick_paise: 50 }
      - { max_price_paise: 2000000, tick_paise: 100 }
      - { max_price_paise: null, tick_paise: 500 }
    equity_intraday_fees:
      brokerage_pct: "0.0003"
      brokerage_cap_paise: 2000
      stt_sell_pct: "0.00025"
      exchange_txn_pct: "0.0000307"
      sebi_turnover_pct: "0.000001"
      stamp_duty_buy_pct: "0.00003"
      gst_pct: "0.18"

  - id: nse_eq_2026_sebi_algo_go_live
    effective_from: 2026-04-01
    effective_to: 2026-08-02
    notes: "SEBI retail algo framework mandatory for all brokers (static IP, daily 2FA, <10 OPS, no bare MARKET)."
    sessions_ist:
      pre_open_start: "09:00"
      pre_open_end: "09:15"
      cts_open: "09:15"
      cts_close_fo_stocks: "15:30"
      cts_close_non_fo_stocks: "15:30"
      cas_enabled: false
      cas_start: null
      cas_end: null
      fo_derivatives_close: "15:30"
      intraday_squareoff_fo_stocks: "15:18"
      intraday_squareoff_non_fo_stocks: "15:18"
    sebi_algo:
      max_client_ops: 8
      static_ip_required: true
      allow_unprotected_market_orders: false
    tick_bands_paise:
      - { max_price_paise: 24999, tick_paise: 1 }
      - { max_price_paise: 100000, tick_paise: 5 }
      - { max_price_paise: 500000, tick_paise: 10 }
      - { max_price_paise: 1000000, tick_paise: 50 }
      - { max_price_paise: 2000000, tick_paise: 100 }
      - { max_price_paise: null, tick_paise: 500 }
    equity_intraday_fees:
      brokerage_pct: "0.0003"
      brokerage_cap_paise: 2000
      stt_sell_pct: "0.00025"
      exchange_txn_pct: "0.0000307"
      sebi_turnover_pct: "0.000001"
      stamp_duty_buy_pct: "0.00003"
      gst_pct: "0.18"

  - id: nse_eq_2026_cas_phase1
    effective_from: 2026-08-03
    effective_to: null
    notes: "NSE Circular 74/2026: Closing Auction Session (15:15-15:35) for F&O stocks; F&O extended to 15:40."
    sessions_ist:
      pre_open_start: "09:00"
      pre_open_end: "09:15"
      cts_open: "09:15"
      cts_close_fo_stocks: "15:15"
      cts_close_non_fo_stocks: "15:30"
      cas_enabled: true
      cas_start: "15:15"
      cas_end: "15:35"
      fo_derivatives_close: "15:40"
      intraday_squareoff_fo_stocks: "15:04"
      intraday_squareoff_non_fo_stocks: "15:18"
    sebi_algo:
      max_client_ops: 8
      static_ip_required: true
      allow_unprotected_market_orders: false
    tick_bands_paise:
      - { max_price_paise: 24999, tick_paise: 1 }
      - { max_price_paise: 100000, tick_paise: 5 }
      - { max_price_paise: 500000, tick_paise: 10 }
      - { max_price_paise: 1000000, tick_paise: 50 }
      - { max_price_paise: 2000000, tick_paise: 100 }
      - { max_price_paise: null, tick_paise: 500 }
    equity_intraday_fees:
      brokerage_pct: "0.0003"
      brokerage_cap_paise: 2000
      stt_sell_pct: "0.00025"
      exchange_txn_pct: "0.0000307"
      sebi_turnover_pct: "0.000001"
      stamp_duty_buy_pct: "0.00003"
      gst_pct: "0.18"
```

```python
# src/tradeassist/config/market_rules.py
from __future__ import annotations

from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from ruamel.yaml import YAML


class SessionTimings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    pre_open_start: time
    pre_open_end: time
    cts_open: time
    cts_close_fo_stocks: time
    cts_close_non_fo_stocks: time
    cas_enabled: bool
    cas_start: time | None = None
    cas_end: time | None = None
    fo_derivatives_close: time
    intraday_squareoff_fo_stocks: time
    intraday_squareoff_non_fo_stocks: time

    @model_validator(mode="after")
    def validate_session_order(self) -> SessionTimings:
        if not (self.pre_open_start < self.pre_open_end <= self.cts_open):
            raise ValueError("Pre-open window must strictly precede continuous trading open.")
        if self.intraday_squareoff_fo_stocks >= self.cts_close_fo_stocks:
            raise ValueError("F&O equity square-off must precede F&O CTS close.")
        if self.intraday_squareoff_non_fo_stocks >= self.cts_close_non_fo_stocks:
            raise ValueError("Non-F&O square-off must precede non-F&O CTS close.")
        if self.cas_enabled and (self.cas_start is None or self.cas_end is None):
            raise ValueError("cas_start and cas_end are required when cas_enabled=True.")
        return self


class SebiAlgoLimits(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    max_client_ops: int = Field(ge=1, le=9)
    static_ip_required: bool
    allow_unprotected_market_orders: Literal[False]


class TickBand(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    max_price_paise: int | None = Field(default=None, gt=0)
    tick_paise: int = Field(gt=0)


class EquityIntradayFees(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    brokerage_pct: Decimal
    brokerage_cap_paise: int = Field(ge=0)
    stt_sell_pct: Decimal
    exchange_txn_pct: Decimal
    sebi_turnover_pct: Decimal
    stamp_duty_buy_pct: Decimal
    gst_pct: Decimal


class MarketRuleVersion(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    effective_from: date
    effective_to: date | None = None
    notes: str = ""
    sessions_ist: SessionTimings
    sebi_algo: SebiAlgoLimits
    tick_bands_paise: tuple[TickBand, ...]
    equity_intraday_fees: EquityIntradayFees

    @field_validator("tick_bands_paise")
    @classmethod
    def validate_tick_bands(cls, bands: tuple[TickBand, ...]) -> tuple[TickBand, ...]:
        if not bands or bands[-1].max_price_paise is not None:
            raise ValueError("Final tick band must be open-ended (max_price_paise=None).")
        prev_max = 0
        for band in bands[:-1]:
            if band.max_price_paise is None or band.max_price_paise <= prev_max:
                raise ValueError("Tick band ceilings must be strictly ascending.")
            prev_max = band.max_price_paise
        return bands

    @model_validator(mode="after")
    def validate_dates(self) -> MarketRuleVersion:
        if self.effective_to is not None and self.effective_to < self.effective_from:
            raise ValueError(f"{self.id}: effective_to precedes effective_from.")
        return self

    def tick_size_for_price(self, price_paise: int) -> int:
        for band in self.tick_bands_paise:
            if band.max_price_paise is None or price_paise <= band.max_price_paise:
                return band.tick_paise
        raise RuntimeError("Unreachable: open-ended tick band guaranteed.")


class MarketRulesRegistry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1]
    versions: tuple[MarketRuleVersion, ...]

    @model_validator(mode="after")
    def validate_contiguous_timeline(self) -> MarketRulesRegistry:
        if not self.versions:
            raise ValueError("market_rules.yaml must define at least one rule version.")
        for idx, curr in enumerate(self.versions):
            is_last = idx == len(self.versions) - 1
            if not is_last and curr.effective_to is None:
                raise ValueError(
                    f"{curr.id}: non-terminal rule version cannot have null effective_to."
                )
            if is_last and curr.effective_to is not None:
                raise ValueError(f"{curr.id}: final rule version must have effective_to=null.")
            if idx > 0:
                prev = self.versions[idx - 1]
                if prev.effective_to is None:
                    raise ValueError(f"{prev.id}: non-terminal rule version missing effective_to.")
                expected_next = prev.effective_to + timedelta(days=1)
                if curr.effective_from < expected_next:
                    raise ValueError(f"Overlap between {prev.id} and {curr.id}.")
                if curr.effective_from > expected_next:
                    raise ValueError(
                        f"Calendar gap between {prev.id} ({prev.effective_to}) "
                        f"and {curr.id} ({curr.effective_from})."
                    )
        return self

    def for_date(self, trading_date: date) -> MarketRuleVersion:
        for v in self.versions:
            if trading_date >= v.effective_from and (
                v.effective_to is None or trading_date <= v.effective_to
            ):
                return v
        raise KeyError(f"No NSE market rule version covers {trading_date.isoformat()}.")


def load_market_rules(path: Path) -> MarketRulesRegistry:
    yaml = YAML(typ="safe")  # YAML 1.2 strict safe loader
    raw = yaml.load(path.read_text(encoding="utf-8"))
    return MarketRulesRegistry.model_validate(raw)
```

### 3. Injectable Clock Abstraction (src/tradeassist/core/clock.py)

```python
# src/tradeassist/core/clock.py
from __future__ import annotations

import asyncio
import heapq
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime
from typing import Protocol, runtime_checkable
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


@runtime_checkable
class Clock(Protocol):
    def timestamp_ns(self) -> int: ...
    def monotonic_ns(self) -> int: ...
    def now_utc(self) -> datetime: ...
    def now_ist(self) -> datetime: ...
    def today_ist(self) -> date: ...
    async def sleep(self, seconds: float) -> None: ...
    def schedule_at(
        self, when: datetime, coro_fn: Callable[[], Awaitable[None]]
    ) -> asyncio.Task[None]: ...


class RealClock:
    def timestamp_ns(self) -> int:
        return time.time_ns()

    def monotonic_ns(self) -> int:
        return time.monotonic_ns()

    def now_utc(self) -> datetime:
        return datetime.fromtimestamp(self.timestamp_ns() / 1_000_000_000, tz=UTC)

    def now_ist(self) -> datetime:
        return self.now_utc().astimezone(IST)

    def today_ist(self) -> date:
        return self.now_ist().date()

    async def sleep(self, seconds: float) -> None:
        if seconds > 0:
            await asyncio.sleep(seconds)

    def schedule_at(
        self, when: datetime, coro_fn: Callable[[], Awaitable[None]]
    ) -> asyncio.Task[None]:
        if when.tzinfo is None:
            raise ValueError("schedule_at requires a timezone-aware datetime.")

        async def _runner() -> None:
            delay = (when.astimezone(UTC) - self.now_utc()).total_seconds()
            if delay > 0:
                await self.sleep(delay)
            await coro_fn()

        return asyncio.create_task(_runner())


class SimClock:
    """Deterministic virtual clock for fast-forward asyncio simulation and backtests."""

    def __init__(self, start_utc: datetime) -> None:
        if start_utc.tzinfo is None:
            raise ValueError("SimClock requires a timezone-aware start datetime.")
        self._now_ns: int = int(start_utc.astimezone(UTC).timestamp() * 1_000_000_000)
        self._seq: int = 0
        self._waiters: list[tuple[int, int, asyncio.Future[None]]] = []

    def timestamp_ns(self) -> int:
        return self._now_ns

    def monotonic_ns(self) -> int:
        return self._now_ns

    def now_utc(self) -> datetime:
        return datetime.fromtimestamp(self._now_ns / 1_000_000_000, tz=UTC)

    def now_ist(self) -> datetime:
        return self.now_utc().astimezone(IST)

    def today_ist(self) -> date:
        return self.now_ist().date()

    async def sleep(self, seconds: float) -> None:
        if seconds <= 0:
            await asyncio.sleep(0)
            return
        wake_ns = self._now_ns + int(seconds * 1_000_000_000)
        fut: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._seq += 1
        heapq.heappush(self._waiters, (wake_ns, self._seq, fut))
        await fut

    def schedule_at(
        self, when: datetime, coro_fn: Callable[[], Awaitable[None]]
    ) -> asyncio.Task[None]:
        if when.tzinfo is None:
            raise ValueError("schedule_at requires a timezone-aware datetime.")

        async def _runner() -> None:
            delay = (when.astimezone(UTC) - self.now_utc()).total_seconds()
            if delay > 0:
                await self.sleep(delay)
            await coro_fn()

        return asyncio.create_task(_runner())

    async def advance_to(self, target: datetime) -> None:
        if target.tzinfo is None:
            raise ValueError("advance_to requires a timezone-aware datetime.")
        target_ns = int(target.astimezone(UTC).timestamp() * 1_000_000_000)
        if target_ns < self._now_ns:
            raise ValueError("SimClock cannot move backward.")
        while self._waiters and self._waiters[0][0] <= target_ns:
            wake_ns, _, fut = heapq.heappop(self._waiters)
            if fut.cancelled():
                continue
            self._now_ns = wake_ns
            if not fut.done():
                fut.set_result(None)
            await asyncio.sleep(0)  # Yield to let woken coroutines run & schedule next timers
        self._now_ns = target_ns
        await asyncio.sleep(0)
```

### 4. Tamper-Evident SHA-256 Hash-Chained Audit Log DDL (migrations/audit_hash_chain.sql)

```sql
-- PostgreSQL 18.7 tamper-evident append-only audit trail (SEBI 5-year compliance)
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE audit.event_log (
    seq_id              BIGINT GENERATED ALWAYS AS IDENTITY,
    occurred_at_utc     TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    trading_date_ist    DATE NOT NULL,
    correlation_id      UUID NOT NULL,
    event_type          VARCHAR(64) NOT NULL,
    entity_type         VARCHAR(32) NOT NULL,
    entity_id           VARCHAR(128) NOT NULL,
    canonical_payload   TEXT NOT NULL,          -- Must be orjson OPT_SORT_KEYS UTF-8 JSON
    prev_hash           CHAR(64) NOT NULL,
    row_hash            CHAR(64) NOT NULL,
    PRIMARY KEY (trading_date_ist, seq_id)
) PARTITION BY RANGE (trading_date_ist);

-- Monthly partitions (excluded from Alembic autogenerate in env.py include_object)
CREATE TABLE audit.event_log_p2026_11 PARTITION OF audit.event_log
    FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');
CREATE TABLE audit.event_log_p2026_12 PARTITION OF audit.event_log
    FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');

CREATE INDEX idx_audit_event_corr ON audit.event_log (correlation_id);
CREATE INDEX idx_audit_event_entity ON audit.event_log (entity_type, entity_id, occurred_at_utc);

-- Single-row chain anchor serialized by transaction-scoped advisory lock
CREATE TABLE audit.chain_head (
    chain_id        SMALLINT PRIMARY KEY CHECK (chain_id = 1),
    last_seq_id     BIGINT NOT NULL DEFAULT 0,
    last_hash       CHAR(64) NOT NULL
);
INSERT INTO audit.chain_head (chain_id, last_seq_id, last_hash)
VALUES (1, 0, repeat('0', 64))
ON CONFLICT (chain_id) DO NOTHING;

CREATE OR REPLACE FUNCTION audit.fn_compute_hash_chain()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_prev_hash CHAR(64);
    v_digest_input TEXT;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtext('tradeassist_audit_chain_v1'));

    SELECT last_hash INTO v_prev_hash
    FROM audit.chain_head
    WHERE chain_id = 1
    FOR UPDATE;

    NEW.prev_hash := v_prev_hash;
    v_digest_input := concat_ws(
        '|',
        NEW.prev_hash,
        NEW.seq_id::TEXT,
        to_char(NEW.occurred_at_utc AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
        NEW.trading_date_ist::TEXT,
        NEW.correlation_id::TEXT,
        NEW.event_type,
        NEW.entity_type,
        NEW.entity_id,
        NEW.canonical_payload
    );
    NEW.row_hash := encode(digest(v_digest_input, 'sha256'), 'hex');

    UPDATE audit.chain_head
    SET last_seq_id = NEW.seq_id, last_hash = NEW.row_hash
    WHERE chain_id = 1;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION audit.fn_forbid_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'audit.event_log is append-only; % is prohibited', TG_OP
        USING ERRCODE = 'insufficient_privilege';
END;
$$;

CREATE TRIGGER trg_audit_hash_chain
    BEFORE INSERT ON audit.event_log
    FOR EACH ROW EXECUTE FUNCTION audit.fn_compute_hash_chain();

CREATE TRIGGER trg_audit_no_update_delete
    BEFORE UPDATE OR DELETE ON audit.event_log
    FOR EACH ROW EXECUTE FUNCTION audit.fn_forbid_mutation();

-- Least-privilege runtime grants (PostgreSQL disallows TRUNCATE triggers on partitioned parents,
-- so TRUNCATE protection is enforced via REVOKE + non-owner runtime role tradeassist_app)
REVOKE ALL ON SCHEMA audit FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA audit FROM PUBLIC;
REVOKE UPDATE, DELETE, TRUNCATE ON audit.event_log FROM tradeassist_app;
GRANT USAGE ON SCHEMA audit TO tradeassist_app;
GRANT INSERT, SELECT ON audit.event_log TO tradeassist_app;
-- tradeassist_app intentionally holds ZERO privileges on audit.chain_head
```

### 5. Non-Blocking Redacting structlog Configuration (src/tradeassist/core/logging.py)

```python
# src/tradeassist/core/logging.py
from __future__ import annotations

import atexit
import logging
import logging.handlers
import queue
import re
import sys
from collections.abc import MutableMapping
from typing import Any

import orjson
import structlog

from tradeassist.core.clock import Clock, IST

_SENSITIVE_KEY_RE = re.compile(
    r"(token|secret|password|passwd|api[_-]?key|totp|pin|authorization|cookie|private[_-]?key)",
    re.IGNORECASE,
)
_SENSITIVE_VAL_RE = re.compile(
    r"(sk-ant-[A-Za-z0-9_-]+|Bearer\s+[A-Za-z0-9._-]+|eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+|[?&](?:token|api_key|access_token)=[^&\s]+)",
    re.IGNORECASE,
)


def _scrub(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: "[REDACTED]" if _SENSITIVE_KEY_RE.search(str(k)) else _scrub(v)
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_scrub(i) for i in obj]
    if isinstance(obj, str):
        return _SENSITIVE_VAL_RE.sub("[REDACTED]", obj)
    return obj


def _redact_processor(
    _logger: Any, _method: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    for key in list(event_dict.keys()):
        if _SENSITIVE_KEY_RE.search(key):
            event_dict[key] = "[REDACTED]"
        else:
            event_dict[key] = _scrub(event_dict[key])
    return event_dict


def configure_logging(clock: Clock, level: str = "INFO") -> logging.handlers.QueueListener:
    def _ist_timestamper(
        _logger: Any, _method: str, event_dict: MutableMapping[str, Any]
    ) -> MutableMapping[str, Any]:
        now = clock.now_utc()
        event_dict["ts_ist"] = now.astimezone(IST).isoformat(timespec="milliseconds")
        event_dict["ts_ns"] = clock.timestamp_ns()
        return event_dict

    log_queue: queue.Queue[logging.LogRecord] = queue.Queue(maxsize=10_000)
    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(logging.Formatter("%(message)s"))

    listener = logging.handlers.QueueListener(log_queue, stdout_handler, respect_handler_level=True)
    listener.start()
    atexit.register(listener.stop)

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(getattr(logging, level.upper()))
    root.addHandler(logging.handlers.QueueHandler(log_queue))

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            _ist_timestamper,
            _redact_processor,
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(
                serializer=lambda obj, **kw: orjson.dumps(obj, default=str).decode("utf-8")
            ),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
    return listener
```

### 6. Multi-Stage Dockerfile (execution vs research Targets) and docker-compose.exec.yml

```dockerfile
# syntax=docker/dockerfile:1.10
ARG PYTHON_VERSION=3.14-slim-bookworm

FROM ghcr.io/astral-sh/uv:0.13.10 AS uv-bin

# ---- Base Builder ----
FROM python:${PYTHON_VERSION} AS builder-base
COPY --from=uv-bin /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0 \
    UV_FROZEN=1
WORKDIR /app

# ---- Execution Builder (NO torch / NO sentence-transformers / NO anthropic) ----
FROM builder-base AS builder-execution
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --group execution --no-install-project
COPY src ./src
COPY config ./config
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --group execution --no-editable

# ---- Research Builder (PyTorch + BGE-Large + DuckDB + Anthropic + curl_cffi) ----
FROM builder-base AS builder-research
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --group research --no-install-project
COPY src ./src
COPY config ./config
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --group research --no-editable

# ---- Final Target: Hardened Execution Image ----
FROM python:${PYTHON_VERSION} AS execution
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 tradeassist \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin tradeassist
WORKDIR /app
COPY --from=builder-execution --chown=10001:10001 /app/.venv /app/.venv
COPY --from=builder-execution --chown=10001:10001 /app/config /app/config
ENV PATH="/app/.venv/bin:$PATH" \
    TZ="Asia/Kolkata" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
STOPSIGNAL SIGTERM
ENTRYPOINT ["python", "-m", "tradeassist.apps.execution"]

# ---- Final Target: Research Image ----
FROM python:${PYTHON_VERSION} AS research
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 tradeassist \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin tradeassist
WORKDIR /app
COPY --from=builder-research --chown=10001:10001 /app/.venv /app/.venv
COPY --from=builder-research --chown=10001:10001 /app/config /app/config
ENV PATH="/app/.venv/bin:$PATH" \
    TZ="Asia/Kolkata" \
    PYTHONUNBUFFERED=1
USER 10001:10001
ENTRYPOINT ["python", "-m", "tradeassist.apps.research"]
```

```yaml
# docker-compose.exec.yml (Supervised by host systemd with StartLimitBurst=3)
services:
  postgres:
    image: postgres:18.7-bookworm
    restart: unless-stopped
    read_only: true
    tmpfs:
      - /tmp
      - /var/run/postgresql
    environment:
      POSTGRES_DB: tradeassist_prod
      POSTGRES_USER: tradeassist_admin
      POSTGRES_PASSWORD_FILE: /run/secrets/pg_admin_password
    volumes:
      - pg_exec_data:/var/lib/postgresql/data
      - /run/tradeassist-secrets:/run/secrets:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U tradeassist_admin -d tradeassist_prod"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks: [exec_internal]

  valkey:
    image: valkey/valkey:8.1.12-alpine
    restart: unless-stopped
    read_only: true
    command: >
      sh -c 'valkey-server --appendonly yes --appendfsync everysec
      --aof-use-rdb-preamble yes --maxmemory 512mb --maxmemory-policy noeviction
      --requirepass "$(cat /run/secrets/valkey_password)"'
    volumes:
      - valkey_exec_data:/data
      - /run/tradeassist-secrets:/run/secrets:ro
    healthcheck:
      test: ["CMD-SHELL", "valkey-cli -a \"$(cat /run/secrets/valkey_password)\" ping | grep -q PONG"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks: [exec_internal]

  engine:
    build:
      context: .
      target: execution
    image: tradeassist-exec:${IMAGE_TAG:-latest}
    restart: "no"  # Bounded restarts handled by outer systemd unit (StartLimitBurst=3)
    stop_grace_period: 35s
    read_only: true
    security_opt: ["no-new-privileges:true"]
    cap_drop: ["ALL"]
    tmpfs: ["/tmp"]
    environment:
      TRADEASSIST_ENV: prod
      TRADEASSIST_SSM_PREFIX: /tradeassist/prod
      TRADEASSIST_HALT_SENTINEL_PATH: /var/lib/tradeassist/TRADING_HALTED
    volumes:
      - halt_state:/var/lib/tradeassist
    depends_on:
      postgres: { condition: service_healthy }
      valkey: { condition: service_healthy }
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"]
      interval: 10s
      timeout: 3s
      retries: 3
    networks: [exec_internal]

volumes:
  pg_exec_data:
  valkey_exec_data:
  halt_state:

networks:
  exec_internal:
    driver: bridge
```

### 7. GitHub Actions CI/CD with NSE Market-Hours Deploy Block (.github/workflows/ci-cd.yml)

```yaml
name: TradeAssist CI/CD
on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:
    inputs:
      emergency_halt_override:
        description: "Type HALT_CONFIRMED only after confirming TRADING_HALTED during NSE hours"
        required: false
        default: ""

permissions:
  contents: read

jobs:
  quality-and-security:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
      - uses: astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d # v10.4.0
        with:
          version: "0.13.10"
          python-version: "3.14"
          enable-cache: auto
          prune-cache: false
      - run: uv sync --locked --group dev --group execution
      - run: uv run ruff check .
      - run: uv run ruff format --check .
      - run: uv run mypy --strict -n auto src tests
      - run: uv run lint-imports
      - run: uv run python scripts/ast_guardrails.py src/

  unit-and-integration:
    needs: quality-and-security
    runs-on: ubuntu-24.04
    strategy:
      fail-fast: false
      matrix:
        python-version: ["3.13", "3.14"]
    services:
      postgres:
        image: pgvector/pgvector:pg18
        env:
          POSTGRES_DB: tradeassist_test
          POSTGRES_USER: tradeassist_admin
          POSTGRES_PASSWORD: test_password
        ports: ["5432:5432"]
        options: >-
          --health-cmd="pg_isready -U tradeassist_admin -d tradeassist_test"
          --health-interval=5s --health-timeout=3s --health-retries=10
      valkey:
        image: valkey/valkey:8.1.12-alpine
        ports: ["6379:6379"]
        options: >-
          --health-cmd="valkey-cli ping | grep -q PONG"
          --health-interval=5s --health-timeout=3s --health-retries=10
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d # v10.4.0
        with:
          version: "0.13.10"
          python-version: ${{ matrix.python-version }}
          enable-cache: auto
          prune-cache: false
      - run: uv sync --locked --group dev --group execution
      - env:
          TEST_DATABASE_URL: postgresql+asyncpg://tradeassist_admin:test_password@127.0.0.1:5432/tradeassist_test
          TEST_VALKEY_URL: redis://127.0.0.1:6379/0
        run: |
          uv run pytest --cov=src/tradeassist --cov-report=json --cov-fail-under=80
          uv run python scripts/check_pkg_coverage.py coverage.json

  verify-docker-isolation:
    needs: unit-and-integration
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - name: Build execution image and assert zero ML/research packages
        run: |
          docker build --target execution -t tradeassist:exec-ci .
          docker run --rm --entrypoint python tradeassist:exec-ci -c "
          import importlib.util
          banned = ['torch', 'sentence_transformers', 'anthropic', 'curl_cffi', 'pymupdf']
          found = [m for m in banned if importlib.util.find_spec(m) is not None]
          assert not found, f'Banned packages found in execution image: {found}'
          print('Execution image purity verified.')
          "

  deploy-prod-execution:
    if: github.ref == 'refs/heads/main' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch')
    needs: verify-docker-isolation
    runs-on: ubuntu-24.04
    environment: production
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - name: Enforce NSE market-hours deploy freeze (08:00-16:00 IST Mon-Fri + special sessions)
        run: |
          DOW=$(TZ='Asia/Kolkata' date +%u)    # 1=Mon .. 7=Sun
          HHMM=$(TZ='Asia/Kolkata' date +%H%M) # 0000 .. 2359
          TODAY=$(TZ='Asia/Kolkata' date +%Y-%m-%d)
          SPECIAL_SESSION=0
          if [ -f config/nse_calendar_overrides.yaml ] && grep -q "$TODAY" config/nse_calendar_overrides.yaml; then
            SPECIAL_SESSION=1
          fi
          echo "Current IST: date=$TODAY day=$DOW time=$HHMM special=$SPECIAL_SESSION"
          if { [ "$DOW" -le 5 ] && [ "$HHMM" -ge 0800 ] && [ "$HHMM" -le 1600 ]; } || [ "$SPECIAL_SESSION" -eq 1 ]; then
            if [ "${{ github.event.inputs.emergency_halt_override }}" != "HALT_CONFIRMED" ]; then
              echo "::error::Production deploys blocked during NSE trading/special session window."
              exit 1
            fi
            echo "::warning::Emergency override accepted (HALT_CONFIRMED)."
          fi
      - name: Trigger SSM deployment on ap-south-1 Execution Node
        run: echo "Push signed digest to ECR and execute aws ssm send-command roll-out"
```

### 8. Pre-Commit Config and Custom AST Guardrails (.pre-commit-config.yaml and scripts/ast_guardrails.py)

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.17.6
    hooks:
      - id: ruff-check
        args: [--fix, --exit-non-zero-on-fix]
      - id: ruff-format

  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.30.1
    hooks:
      - id: gitleaks

  - repo: local
    hooks:
      - id: tradeassist-ast-guardrails
        name: Ban direct wall-clock calls and bare MARKET orders
        entry: uv run python scripts/ast_guardrails.py
        language: system
        types: [python]
        files: ^src/
      - id: tradeassist-import-linter
        name: Enforce hexagonal & execution-isolation import boundaries
        entry: uv run lint-imports
        language: system
        pass_filenames: false
```

```python
# scripts/ast_guardrails.py
"""Fail-closed AST checker enforcing TradeAssist clock & SEBI order-type invariants."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

CLOCK_ALLOWLIST = {Path("src/tradeassist/core/clock.py")}
BANNED_WALL_CALLS = {
    ("datetime", "now"),
    ("datetime", "utcnow"),
    ("date", "today"),
    ("time", "time"),
    ("time", "time_ns"),
}


def check_file(path: Path) -> list[str]:
    errors: list[str] = []
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    rel = path.resolve().relative_to(Path.cwd().resolve()) if path.is_absolute() else path

    for node in ast.walk(tree):
        # 1. Ban direct wall-clock reads outside clock.py
        if rel not in CLOCK_ALLOWLIST and isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                pair = (node.func.value.id, node.func.attr)
                if pair in BANNED_WALL_CALLS:
                    errors.append(
                        f"{rel}:{node.lineno}: Direct wall-clock call '{pair[0]}.{pair[1]}()' banned; inject Clock."
                    )
        # 2. Ban bare MARKET order types (SEBI NSE/MSD/67753 compliance)
        if isinstance(node, ast.Attribute) and node.attr == "MARKET":
            errors.append(
                f"{rel}:{node.lineno}: OrderType.MARKET banned under SEBI NSE/MSD/67753; use LIMIT or SL_LIMIT."
            )
        if isinstance(node, ast.keyword) and node.arg in {"order_type", "orderType"}:
            if isinstance(node.value, ast.Constant) and str(node.value.value).upper() == "MARKET":
                errors.append(
                    f"{rel}:{node.lineno}: Literal order_type='MARKET' banned; use LIMIT or SL_LIMIT."
                )
    return errors


def main(argv: list[str]) -> int:
    targets: list[Path] = []
    for raw in argv:
        p = Path(raw)
        targets.extend(p.rglob("*.py") if p.is_dir() else [p])
    all_errors: list[str] = []
    for f in sorted(targets):
        all_errors.extend(check_file(f))
    if all_errors:
        print("\n".join(all_errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:] or ["src"]))
```

### 9. Lean CLAUDE.md Skeleton (Under 100 Lines)

TradeAssist (nse-alpha-engine) Agent Instructions@AGENTS.mdSystem ScopeSingle-user, asyncio Python 3.14 intraday trading engine for NSE India cash equities.Two isolated AWS ap-south-1 targets:Execution Node (Static IPv4): Slim container (--group execution), Postgres 18.7, Valkey 8.1.12. ZERO torch, sentence-transformers, anthropic, or curl_cffi.Research Node (Dynamic IP): Analytics (--group research), Polars 2.2, DuckDB 2.0, pgvector halfvec(1024), local BAAI/bge-large-en-v1.5, Anthropic SDK.Canonical Verification CommandsLint & format: uv run ruff check . && uv run ruff format --check .Strict types: uv run mypy --strict -n auto src testsArchitecture & AST gates: uv run lint-imports && uv run python scripts/ast_guardrails.py src/Unit tests (fast): uv run pytest -m "not integration and not benchmark"Integration tests: uv run pytest -m integrationNever mark work done until lint, strict mypy, AST guardrails, and relevant tests exit 0.Non-Negotiable Domain Invariants (With Required Replacements)Time: Never call datetime.now(), date.today(), or time.time(). Always inject clock: Clock (clock.now_utc(), clock.now_ist(), clock.monotonic_ns()).Money & Ticks: Represent all order prices, limits, fills, and balances as Paise (int, 1 INR = 100 paise). Never use float in OMS/risk. Use Decimal only inside statutory fee settlement. Validate tick grids against market_rules.yaml (NSE/CMTR/67133).SEBI 2026 Order Safety: Never emit bare MARKET orders (NSE/MSD/67753). Use OrderType.LIMIT or OrderType.SL_LIMIT with tick-aligned prices. Keep client order dispatch <= 8 OPS.NSE CAS (Effective Aug 3, 2026): F&O-eligible cash equities (is_cas_eligible=True) end continuous trading at 15:15 IST (not 15:30). Always enforce F&O equity intraday square-off at 15:04 IST via market_rules.for_date(clock.today_ist()).YAML 1.2 Only: Parse YAML exclusively with ruamel.yaml.YAML(typ="safe"). Never import yaml (PyYAML 1.1 parses unquoted 15:15 as integer 915).Polars 2.x Ordering: Polars 2.0+ runs lazy queries on the streaming engine and does NOT preserve row order across join, group_by, or unpivot. Always pass maintain_order="left" or add an explicit .sort(...).Secrets & Environment: Never read .env files or log tokens/URLs with ?token=. Production secrets come from AWS SSM Parameter Store into memory; LiveBrokerAdapter requires env=="prod" + live_trading_armed=="YES_LIVE_MONEY".On-Demand Reference Docs (Read Only When Relevant)Database migrations & Alembic pitfalls: docs/runbooks/alembic-postgres18.mdBroker adapter field quirks (Dhan/Kite/Upstox/FYERS/Angel): docs/reference/broker-schemas.mdEmergency halt & reconciliation SOP: docs/runbooks/halt-and-recovery.md

Pair CLAUDE.md with .claude/settings.json defining permissions.deny on Read(.env*) / Read(**/*secrets*) and a deterministic Stop hook running uv run ruff check . && uv run python scripts/ast_guardrails.py src/.

---

## Key Risks and Open Questions for Phase 1 Readiness

**Primary Broker Selection and Python 3.14 SDK Audit:** Although Phase 0 abstracts brokers behind BrokerGateway, Phase 1 requires selecting a primary and backup Indian broker. Zerodha Kite Connect charges ₹500/month for real-time WebSocket + historical data (3,000 WS instruments, 3 req/sec historical, personal execution API free, kiteconnect 5.2.2); DhanHQ charges ₹499 + GST per 30 days for Data APIs (5,000 WS instruments, 20-level and 200-level market depth, CAS Live Feed added August 2026, 5 req/sec data, 10 OPS orders, dhanhq 2.3.0); Upstox provides free Trading + Data APIs (claiming <45 ms order execution, 50 req/sec non-order quotes, upstox-python-sdk 2.31.0, daily funds maintenance 00:00–05:30 IST); FYERS Standard is free but caps WebSocket at 100 symbols (5,000 on Prime) and blocks accounts for the remainder of the day after >3 per-minute rate-limit breaches; and Angel One SmartAPI is free but caps orders at 9 OPS combined, modifications at 1,000/hour, and ships a stale 1.5.5 SDK. Benchmark DhanHQ v2 vs Upstox vs direct httpx/WS from ap-south-1 before committing to any vendor SDK's synchronous internals.

**AWS ap-south-1 IP Reputation Against Akamai on nseindia.com:** Even with curl_cffi 0.17.0 (impersonate="chrome124"), AWS EC2 IP ranges routinely hit Akamai 403/timeout blocks on nseindia.com. Decide before Phase 1 whether the Dynamic-IP Research Node should run on a non-AWS Indian host/VPS or route corporate-filing scrapes through a clean egress IP while keeping execution strictly on AWS ap-south-1.

**Daily 2FA Morning Login Compliance:** SEBI's April 2026 framework enforces daily OAuth + 2FA login and disallows persistent overnight refresh tokens. While DhanHQ v2.5+ and Angel One expose TOTP-assisted token APIs, Zerodha Kite and Upstox enforce interactive browser OAuth consent flows. Confirm permitted morning auth automation directly with your primary broker's compliance desk prior to Phase 1 go-live.

**NSE CAS Phase 2 Expansion and Settlement Holidays:** NSE launched CAS Phase 1 for F&O stocks on August 3, 2026; SEBI/NSE may broaden CAS coverage in 2027. Establish a monthly exchange-circular audit to append effective-dated blocks to market_rules.yaml and update nse_calendar_overrides.yaml for settlement holidays and weekend special sessions.

**Polars 2.2 Out-of-Core Spill Limits:** Polars 2.0+ begins spilling streaming queries to disk near 80% RAM with a 64 GB default disk budget. Cap POLARS_MAX_THREADS and direct Polars temp spill files onto a dedicated scratch volume on the Research Node so heavy backtests never exhaust the root EBS disk.

---

## Numbered Sources

1. Stratzy Community — SEBI's Retail Algo Trading Rules Explained Simply (Nov 2026): https://community.stratzy.in/t/sebis-retail-algo-trading-rules-explained-simply/1471
2. AlgoIP Compliance Reference — SEBI Circulars & NSE Implementation Standards Timeline (Jun 2026): https://algoip.in/compliance
3. FYERS Support — New SEBI Rules for Retail Algo Trading From April 01, 2026: https://support.fyers.in/portal/en/kb/articles/what-are-the-new-sebi-rules-for-retail-algo-trading-from-april-01-2026
4. QuantPower — SEBI Rules for Algo & Option Trading (2025–2026): https://quantpower.tech/sebi-rules-algo-trading
5. Alice Blue — SEBI Algo Trading Rules for Retail Traders (Apr 2026): https://aliceblueonline.com/blog/sebi-algo-trading-rules-retail-traders-april-2026
6. AlphaQuark — SEBI Retail Algo Trading Rules 2026 Guide (NSE/INVG/69255, NSE/MSD/67753): https://alphaquark.in/blog/sebi-retail-algo-trading-rules-2026-guide
7. SEBI Official Circular SEBI/HO/MIRSD/MIRSD-PoD/P/CIR/2025/132 (Sep 30, 2025): https://www.sebi.gov.in/legal/circulars/sep-2025/extension-of-timeline-for-implementation-of-sebi-circular-dated-february-04-2025-on-safer-participation-of-retail-investors-in-algorithmic-trading-_96979.html
8. Zerodha Brokerage Calculator & Official Charges Schedule (2026): https://zerodha.com/brokerage-calculator/ and https://zerodha.com/charges/
9. Kite Connect Developer Forum, Products Page & Chittorgarh Review — API Pricing & Rate Limits: https://kite.trade/forum/discussion/15980/ratelimits-on-apis, https://zerodha.com/products/api/, https://www.chittorgarh.com/broker/zerodha/api-for-algo-trading-review/18/
10. DhanHQ API v2 Release Notes (v2.3–v2.6), Rate Limits, Full Market Depth & Live Market Feed Docs: https://docs.dhanhq.co/partners/guides/releases, https://docs.dhanhq.co/api/v2/guides/rate-limits, https://dhanhq.co/docs/v2/full-market-depth/, https://dhanhq.co/docs/v2/live-market-feed/
11. KnowYourBrokerage — Dhan Algo Trading Charges & Static IP Verification (Oct 2026): https://knowyourbrokerage.in/dhan/algo-trading
12. NSE India Official — Closing Auction Session (CAS) Specifications: https://www.nseindia.com/static/products-services/closing-auction-session
13. Zerodha Support, ICICI Direct, Groww, MNCL Group & Flattrade — Closing Auction Session (Aug 3, 2026) & Auto-Square-Off Timings: https://support.zerodha.com/category/trading-and-markets/trading-faqs/general/articles/closing-auction-session, https://www.icicidirect.com/faqs/stocks/closing-auction-session-cas-a-step-by-step-guide, https://groww.in/blog/closing-auction-session, https://www.mnclgroup.com/nse-extends-fo-trading-by-10-minutes, https://flattrade.in/kosh/nse-extends-fo-trading-hours-till-340-pm-from-august-3-2026-what-it-means-for-traders/
14. nsepython (rahu.py) — Active & Retired NSE API Endpoints & curl_cffi Session Impersonation: https://github.com/aeron7/nsepython/blob/master/nsepython/rahu.py
15. FYERS API v3 Plans, Rate Limits, Changelog & Symbol Master (isCasEligible): https://fyers.in/api-docs/v3/getting-started/plans-and-limits/, https://fyers.in/api-docs/v3/changelog/, https://fyers.in/api-docs/v3/api/market-information/symbol-master/symbol-master-json/, https://fyers.in/api-docs/v3/api/market-information/symbol-master/symbol-master-file/
16. Angel One SmartAPI Forum, Official Docs & IndFolio 2026 Python Setup Guide (Scrip Master ×100 Scaling & Rate Limits): https://smartapi.angelone.in/smartapi/forum/topic/5254/important-updates-to-smartapi-in-compliance-with-sebi-guidelines, https://indfolio.com/blog/angel-one-smartapi-algo-trading, https://smartapi.angelbroking.com/docs
17. Upstox Trading API & Developer Documentation (Historical v3, Funds, Instruments): https://upstox.com/trading-api/, https://upstox.com/developer/api-documentation/v3/get-historical-candle-data/, https://upstox.com/developer/api-documentation/get-user-fund-margin/
18. Python Developer's Guide — Status of Python Versions (3.10–3.15): https://devguide.python.org/versions/
19. PyPI Core Scientific & Async Packages (Nov 2026): numba (0.68.1) https://pypi.org/project/numba/, polars (2.2.0) https://pypi.org/project/polars/, numpy (2.5.5) https://pypi.org/project/numpy/, pydantic (2.14.4) https://pypi.org/project/pydantic/, pydantic-settings (2.16.3) https://pypi.org/project/pydantic-settings/, torch (2.15.0) https://pypi.org/project/torch/, sentence-transformers (6.3.0) https://pepy.tech/projects/sentence-transformers, anthropic (2.14.0) https://pypi.org/project/anthropic/, curl-cffi (0.17.0) https://pypi.org/project/curl-cffi/, asyncpg (0.32.0) https://pypi.org/project/asyncpg/, psycopg (3.3.9) https://pypi.org/project/psycopg/, duckdb (2.0.1) https://pypi.org/project/duckdb/
20. PyPI Tooling, Typing & Architecture Packages (Nov 2026): uv (0.13.10) https://pypi.org/project/uv/, poetry (2.5.2) https://pypi.org/project/poetry/, pdm (2.29.7) https://pypi.org/project/pdm/, ruff (0.17.6) https://pypi.org/project/ruff/, mypy (2.4.1) https://pypi.org/project/mypy/, basedpyright (1.40.2) https://pypi.org/project/basedpyright/, pyrefly (1.5.0) https://since.dev/packages/pypi/pyrefly, ty https://pydevtools.com/handbook/reference/ty/, import-linter (2.17) https://pypi.org/project/import-linter/, tach https://pypi.org/project/tach/, pre-commit (4.7.0) https://pypi.org/project/pre-commit/, pre-commit-uv (4.4.3) https://pypi.org/project/pre-commit-uv/, casey/just (1.59.0) https://github.com/casey/just/blob/master/CHANGELOG.md
21. Python Type Checkers Comparison (2026): https://pydevtools.com/handbook/explanation/ty-vs-pyrefly/, https://arc.dev/employer-blog/python-type-hints/, https://dev.to/kornilovconstru/pyrefly-150-resolution-and-diagnostic-shifts-require-cicd-review-before-adoption-fem
22. Indian Broker SDK Releases (PyPI & GitHub): dhanhq (2.3.0) https://pypi.org/project/dhanhq/, upstox-python-sdk (2.31.0) https://pypi.org/project/upstox-python-sdk/, fyers-apiv3 (3.3.0) https://pypi.org/project/fyers-apiv3/, kiteconnect (5.2.2) https://pypi.org/project/kiteconnect/, smartapi-python (1.5.5) https://pypi.org/project/smartapi-python/, pykiteconnect Issue #225 https://github.com/zerodha/pykiteconnect/issues/225
23. YAML Libraries & Sexagesimal Pitfall: ruamel.yaml (0.19.1) https://pypi.org/project/ruamel.yaml/0.13.4/, PyYAML (6.0.4) https://pypi.org/project/PyYAML/, strictyaml (1.7.3) https://pypi.org/project/strictyaml/, Hacker News YAML 1.1/1.2 discussion https://news.ycombinator.com/item?id=26671136
24. Calendars, Datetimes, Schedulers & Chrony: pendulum (3.3.0) https://pypi.org/project/pendulum/, whenever (0.11.0) https://pypi.org/project/whenever/, APScheduler (3.11.3 / 4.0.0a6) https://pypi.org/project/APScheduler/, pandas_market_calendars (5.6.1, NSE overhaul PR #479) https://github.com/rsheftel/pandas_market_calendars/blob/master/docs/change_log.rst, exchange_calendars (4.13.3, no XNSE) https://pypi.org/project/exchange_calendars/ & https://github.com/HimanshuJ16/Algo-Trading-Skills/blob/main/skills/global-exchange-holiday-calendar-handling/assets/checklist.md, AWS Chrony 169.254.169.123 https://oneuptime.com/blog/post/2026-02-06-fix-incorrect-span-timestamps-clock-skew/view
25. NSE Official Reference Feeds, Tick-Size Circular (NSE/CMTR/67133) & Broker Masters: Kite https://kite.trade/docs/connect/v3/market-quotes/, Dhan https://dhanhq.co/docs/v2/instruments/, Upstox https://github.com/jinto-ag/upstox_instrument_query, NSE fo_mktlots.csv https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv, NSE sec_list.csv https://sokolinski.com/skille/s/nse-alerts-b56538, Nifty Indices https://quantra.quantinsti.com/community/t/easy-way-to-import-list-of-stocks-part-of-indexes/24099, Tick Bands NSE/CMTR/67133 https://onetradejournal.com/glossary/tick-size & https://www.indusinvest.com/uploads/documents/1767159659_6954b76b9144f_CMTR67774.pdf
26. PostgreSQL 18/19, pgvector, SQLAlchemy 2.1, Alembic, Audit Trail, S3 Object Lock & AWS Pricing: PostgreSQL https://www.postgresql.org/ & https://jd-bots.com/2026/11/21/postgresql-versioning-policy-explained/, pgvector 0.8.7 https://github.com/pgvector/pgvector/blob/master/CHANGELOG.md, pgvector-python 0.5.1 https://github.com/pgvector/pgvector-python/blob/master/CHANGELOG.md, halfvec quantization https://medium.com/@aysebilgegunduz/all-you-need-to-know-about-pgvector-part-6-quantization-0920ffec6203, SQLAlchemy 2.1.9 https://www.sqlalchemy.org/blog/2026/09/24/sqlalchemy-2.1.0-released/, Alembic 1.20.1 https://pypi.org/project/alembic/, Tamper-Evident Audit Trails https://appmaster.io/blog/tamper-evident-audit-trails-postgresql, S3 Object Lock https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html & https://babulal.com.np/blogs/aws-s3-in-depth.html, AWS Mumbai Pricing https://hostethical.com/blog/saas-hosting-india & https://selfhost.dev/blog/managed-postgresql-comparison-2026/
27. Polars 2.0–2.2 Breaking Changes & Benchmarks: https://pola.rs/posts/release-polars-2/, https://medium.com/@andy.a.g/polars-2-0-is-out-37bded27a7b2, https://dev.to/axrisi/polars-20-why-joins-no-longer-keep-their-row-order-3gmh, https://daily.dev/posts/announcing-polars-2-2-t2cbdangb
28. Valkey, Redis, Dragonfly, Messaging, Serialization & uvloop: Valkey Releases https://endoflife.date/valkey & https://valkey.io/download/8.1/, ElastiCache Valkey Pricing https://selfhost.dev/blog/aws-redis-pricing/, Dragonfly DSAL License https://github.com/dragonflydb/dragonfly/releases, redis-py 8.2.0 & Issues https://pypi.org/project/redis/, https://github.com/redis/redis-py/issues/4089, nats-py 2.17.0 https://pypi.org/project/nats-py/, pyzmq 27.3.0 https://pypi.org/project/pyzmq/, msgspec 0.22.0 https://pypi.org/project/msgspec/, orjson 3.13.0 https://pypi.org/project/orjson/, uvloop 0.23.0 https://pypi.org/project/uvloop/ & free-threading https://www.refontelearning.com/blog/free-threaded-python-backend-developers
29. Observability, Security, Secrets & CI/CD: structlog 26.1.0 https://pypi.org/project/structlog/, prometheus-client 0.26.0 https://pypi.org/project/prometheus-client/, opentelemetry-sdk 1.45.2 https://pypi.org/project/opentelemetry-sdk/, Grafana Cloud Free 2026 https://tutorsbot.com/blog/grafana-cloud-pricing-2026-cost, Alertmanager Telegram HTML https://github.com/prometheus/alertmanager/issues/2866, Sentry Free vs GlitchTip https://www.dash0.com/comparisons/best-glitchtip-alternatives & https://temps.sh/blog/8-best-sentry-alternatives-error-tracking-2026, sentry-sdk 3.0.0 https://pypi.org/project/sentry-sdk/, AWS SSM vs Secrets Manager https://www.doppler.com/guides/aws-guides/aws-secrets-manager-vs-parameter-store, cryptography 50.0.2 https://cryptography.io/en/stable/changelog/, Secret Scanning Audit (gitleaks/betterleaks/trufflehog) https://github.com/mokevnin/dev-quality-gates/blob/main/research/cross-cutting.md, actions/checkout v7 https://superci.dev/blog/actions-checkout-v7, astral-sh/setup-uv v10.4.0 https://pydevtools.com/handbook/how-to/how-to-upgrade-setup-uv-in-github-actions/
30. Testing, Agent Context & Reference Architectures: pytest 9.2.0 https://pypi.org/project/pytest/, pytest-asyncio 1.5.0 https://pypi.org/project/pytest-asyncio/ & migration https://thinhdanggroup.github.io/pytest-asyncio-v1-migrate/, hypothesis 6.170.17 https://hypothesis.readthedocs.io/en/latest/changelog.html, time-machine 3.6.0 https://pypi.org/project/time-machine/, respx 0.23.1 https://pypi.org/project/respx/, syrupy 7.0.3 https://pypi.org/project/syrupy/, pytest-benchmark 5.3.1 https://pypi.org/project/pytest-benchmark/, Claude Code Best Practices https://code.claude.com/docs/en/best-practices, AGENTS.md Guide https://munderdiffl.in/blog/agents-md-best-practices/, Rules-File Rot https://getunblocked.com/blog/rules-file-rot/, NautilusTrader v2 Roadmap & Releases https://github.com/nautechsystems/nautilus_trader/issues/4042 & https://github.com/nautechsystems/nautilus_trader/releases, OpenAlgo AGPL Architecture https://www.marketcalls.in/openalgo/why-openalgo-is-licensed-under-agpl-3-0-and-what-it-means-for-brokers-and-traders.html, nse 5.2.0 https://pypi.org/project/nse/, jugaad-data 0.37.0 https://indfolio.com/blog/nse-historical-data-free
