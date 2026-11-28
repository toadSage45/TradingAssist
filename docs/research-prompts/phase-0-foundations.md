# Phase 0 — Deep-Research Prompts for Gemini

Phase 0 has two very different research jobs, so it is split into **two prompts**. Run each one as its **own** Gemini Deep Research session. When one report has to cover both topics, each topic gets researched less deeply.

| Prompt | Covers | Plan tasks |
|---|---|---|
| **0A — Engineering foundations** | Tooling, libraries, data stores, config, clock/calendar, instrument master, audit log, event bus, observability, secrets, CI, testing infra | 0.1–0.8 |
| **0B — Regulatory & market-rule verification** | Checking the 21 regulatory, tax, timing and broker facts that every later phase depends on, against primary sources | 0.9 (§3 of the plan) |

Note: Prompt 0B numbers its items V01–V35. These **don't** match the V01–V21 IDs in §3 of the implementation plan. 0B is a superset: it adds pre-open timings, F&O margin rules, price bands, the NSE terms of use, holidays and tax treatment. Once 0B comes back, I'll renumber the plan's register to the 0B IDs.

Copy everything between the `BEGIN PROMPT` and `END PROMPT` lines into Gemini. When the reports are done, save them as `docs/research-reports/phase-0A.md` and `docs/research-reports/phase-0B.md` (or paste them into the chat).

---

## PROMPT 0A — Engineering Foundations

```text
===== BEGIN PROMPT 0A =====

# ROLE
You are a principal Python platform engineer and SRE who has shipped production, low-latency, event-driven trading systems. Run a deep, source-cited research investigation and produce an implementation-ready report. I will hand your report directly to an AI coding agent that will write the code. It needs exact decisions, pinned versions, configs and pitfalls, not general surveys.

# DATE & FRESHNESS
Today is late November 2026. Prefer sources from 2025–2026. For every library you recommend, state the **latest stable version and its release date** as you found it on PyPI or GitHub releases, plus the minimum supported Python version. If you cannot confirm a version from a primary source, write "UNVERIFIED" instead of guessing. Do not invent version numbers, APIs, config keys or CLI flags.

# SYSTEM CONTEXT (what is being built)
"TradeAssist" (codename nse-alpha-engine) is a single-user, personal-account, AI-assisted **intraday trading system for NSE India cash equities** (F&O comes later). Key traits:
- Python 3.12+ (tell me if 3.13 is now the better choice given numba/polars/broker SDK support), asyncio-based, one main engine process plus a FastAPI API process and a Telegram bot process.
- Deterministic quant core (polars, numpy, numba, pydantic v2). The LLM (Anthropic Claude via the official `anthropic` SDK) is used only off the hot path for analysing corporate filings. Local embeddings (BAAI/bge-large-en-v1.5).
- Market data: broker WebSocket ticks (about 10–200 symbols) aggregated to 1m/3m/5m/15m bars. Target p99 tick-to-decision under 50 ms for 10 active symbols.
- Orders go only through a single gateway that enforces a static-IP check, an 8 orders/sec token bucket, a modification budget and an audit write.
- Stores currently planned: **Postgres 16 + pgvector** (audit log, orders, fills, trades, decisions, filing chunks/embeddings), **Redis 7** (hot cache + Redis Streams for cross-process events), **Parquet + DuckDB** (market-data lake for backtests).
- Deployment: two nodes. An execution node on AWS ap-south-1 (Mumbai) with an Elastic IP that is whitelisted at the broker (SEBI rule), and a research node with a dynamic IP. docker-compose and systemd. Single developer.
- Design laws: deterministic math only (no LLM math); fail closed on unknown state; every signal, decision and order is written to an append-only, hash-chained audit log kept for 5+ years; all timestamps are timezone-aware Asia/Kolkata; no `datetime.now()` anywhere (an injectable Clock is used for live, backtest and replay); regulated constants (tax rates, lot sizes, cutoff times, tick sizes, broker limits) live in a versioned YAML with `effective_from` dates so backtests use the rules in force on each trade date.
- Phase 0 builds only the foundation every later phase relies on: repo/tooling, settings + versioned rules loader, clock and trading calendar, instrument master, DB schema/migrations, audit log, event bus, health/halt state, logging/metrics, secrets, CI, Docker, test infrastructure, and AI-coding-assistant rules (CLAUDE.md).

# RESEARCH QUESTIONS
For EACH numbered topic below, deliver:
(a) the recommended choice, plus 1–2 credible alternatives, in a comparison table (maturity, maintenance activity in 2025–26, performance, async support, typing support, licence, fit for this system);
(b) a clear decision and why;
(c) the pinned version and release date;
(d) a minimal but complete, production-shaped code or config example for this system;
(e) known pitfalls, bugs or gotchas specific to the recommended versions, with links to issues or changelogs where possible;
(f) how to test it.

## T1. Python runtime & project tooling
1. Python 3.12 vs 3.13 (vs 3.14 if released) for this stack: compatibility of numba, polars, pydantic v2, sentence-transformers/torch, curl_cffi, asyncpg/psycopg3, and the Indian broker SDKs (dhanhq, upstox-python-sdk, fyers-apiv3, kiteconnect, smartapi-python). Is free-threading relevant here? (Probably not; confirm.)
2. Package/env manager: `uv` (lockfile, workspaces, Docker best practice, `uv sync --frozen` in CI) vs Poetry vs PDM. Recommended `pyproject.toml` layout (src layout, dependency groups, optional extras for `research` vs `execution` nodes so the execution image stays small and does not ship torch).
3. Linting/formatting: ruff (which rule sets to enable for a financial system, e.g. DTZ for naive datetimes, banning TODO/FIXME, flake8-bugbear, etc.).
4. Type checking: mypy --strict vs pyright/basedpyright (vs any newer Rust-based checker that is production-ready in 2026). Plugin support for pydantic v2, SQLAlchemy 2, polars. Recommend one and give the config.
5. Architecture-boundary enforcement: `import-linter` (or alternatives like tach / pytestarch). Give contracts that enforce: `agents` and `rag` packages may not import `risk` or `execution`; `smc`, `screener` and `risk` may not import `anthropic`; only `execution.gateway` may import broker adapters.
6. pre-commit hooks: ruff, type checker, detect-secrets or gitleaks, a custom hook that blocks naive `datetime.now()` / `date.today()` and the literal order type "MARKET".
7. Task runner (just / make / nox / poe) recommendation.

## T2. Configuration & versioned market rules
1. pydantic-settings v2 best practices for secrets vs non-secret config, multiple env files, nested models, and validation at startup (fail fast).
2. Design for a **time-versioned rules file** (`market_rules.yaml`), where each rule set has `effective_from` (and optional `effective_to`) and `rules_for(date)` returns the rule set in force. Survey any existing libraries or patterns (bitemporal config, effective-dated config) and recommend whether to build this in ~100 lines or use something existing. Give the pydantic model and loader code, plus validation that catches overlapping or gapped date ranges.
3. YAML library choice (ruamel.yaml vs PyYAML vs strictyaml) for a config that humans edit and must not silently mis-type (e.g. "15:00" parsed as a sexagesimal number by YAML 1.1). Show safe parsing of times and decimals (Decimal vs float for tax rates).
4. Money and price representation: float vs `decimal.Decimal` vs integer paise. Recommend a convention for prices, tick rounding, P&L and tax calculations that is fast enough for the hot path and exact enough for contract-note reconciliation. Cite how established trading frameworks handle this (e.g. NautilusTrader's Price/Quantity types).

## T3. Clock, timezone & NSE trading calendar
1. An injectable Clock abstraction (RealClock, SimClock for backtests/replay) that also works with asyncio sleeping and scheduling. Survey how NautilusTrader, backtrader, zipline-reloaded and others do it; recommend a pattern and code.
2. `zoneinfo` vs pendulum vs whenever (or others) for IST-aware datetimes in 2026. Recommend one; note performance in hot loops and interop with polars datetime dtypes (time_zone="Asia/Kolkata").
3. NSE trading calendar: compare `exchange_calendars` (XBOM / XNSE?), `pandas_market_calendars`, and building from NSE's official holiday list. Which exchange codes exist for NSE, how accurate and timely are their holiday updates, and do they handle Muhurat trading, special sessions and ad-hoc closures? Where does NSE officially publish the yearly trading holiday list (equity vs F&O vs currency segments), and in what format? Is there an API or JSON endpoint?
4. Scheduler for IST wall-clock jobs inside the engine: APScheduler 3.x vs 4.x (stability status in 2026), vs a custom asyncio scheduler driven by the injectable Clock (so the same schedule runs in backtests). Recommend one. Pitfalls: missed jobs after process restart, DST (none in IST, but host TZ), misfire grace times.
5. Host time sync: chrony with the Amazon Time Sync Service on EC2 in ap-south-1. How to monitor clock offset and alert at 100 ms.

## T4. Instrument master & symbol mapping
1. What instrument/scrip-master files do Indian brokers publish (Zerodha Kite instruments CSV, Dhan scrip master CSV, Upstox instruments JSON/CSV, FYERS symbol master, Angel One OpenAPIScripMaster JSON)? For each: URL pattern, update time each morning, file size, fields available (tick_size, lot_size, ISIN, instrument token, segment, expiry, price band, F&O flag, CAS eligibility if any).
2. How to build a canonical cross-broker instrument model keyed by ISIN + segment, and handle symbol renames, corporate actions, and series (EQ/BE/BZ).
3. Authoritative sources for: (i) the current NSE F&O underlying list (official NSE file/URL), (ii) the NSE tick-size schedule by price band (latest circular), (iii) daily price bands / circuit limits (NSE file such as the security-wise price band file, URL and format), (iv) sector/industry classification (NSE indices constituents files for NIFTY sectoral indices, URLs).
4. A storage and refresh design (daily 08:00 IST job, validation, diffing against yesterday, alerting on mismatches, staleness rules).

## T5. Persistence: Postgres, migrations, audit log
1. Postgres 16 vs 17 (vs 18 if GA) for this use; TimescaleDB vs plain Postgres partitioning for orders, fills and audit tables at roughly 10k–100k rows/day; pgvector version, HNSW vs IVFFlat for about 1–5 million 1024-dim vectors, recommended index params.
2. Driver/ORM: SQLAlchemy 2.x async + asyncpg vs psycopg3 vs SQLModel vs raw asyncpg for the hot path. Recommend a split (ORM for admin/reporting, raw for hot inserts?) and connection-pool settings.
3. Migrations: Alembic best practices (autogenerate pitfalls, pgvector types, enums, partition management).
4. **Tamper-evident, append-only audit log**: design patterns (hash chaining with SHA-256 of previous row, Merkle/daily anchoring, REVOKE UPDATE/DELETE, triggers), write throughput, how to verify the chain, how to export daily to Parquet/S3 with object-lock or immutability. Any existing libraries? Give the DDL and Python writer code. How do production trading systems retain order audit trails for 5+ years?
5. Should the market-data lake be Parquet + DuckDB, or would ArcticDB, QuestDB, ClickHouse or TimescaleDB be materially better for a single developer storing 1-minute bars for about 250 symbols × several years plus tick capture? Compare and give a partitioning scheme.
6. Backup/restore on AWS: RDS vs self-managed Postgres on the EC2 node (cost for a hobby-scale single user), pgBackRest vs pg_dump to S3, encryption, restore drills.

## T6. Cache, event bus & inter-process messaging
1. Redis 7 vs Valkey 8 vs Dragonfly in 2026 (licensing changes, managed options in ap-south-1, persistence settings for a cache that must survive restarts within a day).
2. Python client: redis-py asyncio (current status; is `aioredis` merged/deprecated?) and connection handling.
3. Cross-process events: Redis Streams (consumer groups, trimming, at-least-once, idempotency) vs NATS JetStream vs ZeroMQ, for about 10–1000 messages/sec. Recommend one.
4. In-process typed event bus on asyncio: bounded queues, back-pressure, priority (risk/kill events must preempt), error isolation per subscriber. Survey existing libraries vs a custom ~200-line implementation and recommend.
5. Serialization for events and caches: orjson vs msgspec vs pydantic `model_dump_json` (speed and type safety). Recommend one, and say whether msgspec Structs should be used on the hot path while pydantic is kept at boundaries.

## T7. Health, fail-closed state & process supervision
1. Patterns for a global "TRADING_HALTED" state with multiple reasons, persisted across restarts, plus watchdogs (no ticks for N s, stale data, clock skew, DB/Redis down).
2. Process supervision: systemd unit best practices vs docker-compose restart policies vs supervisord; graceful shutdown on SIGTERM in asyncio (uvloop) without leaving orders unprotected.
3. Is uvloop still recommended in 2026 on Python 3.12/3.13? Any incompatibilities with curl_cffi, asyncpg or broker SDKs?

## T8. Logging, metrics, tracing, alerting
1. structlog configuration for JSON logs with IST timestamps, contextvars (symbol, setup_id, order_id), a redaction processor for secrets, and high-throughput logging without blocking the event loop (QueueHandler?).
2. Metrics: prometheus-client vs OpenTelemetry metrics SDK in 2026; key metrics and histogram bucket choices for latency in ms.
3. Tracing: is OpenTelemetry worth it for a single-node system? Lightweight setup if yes.
4. Dashboards and alerting stack for a single developer at minimal cost: self-hosted Prometheus + Grafana + Alertmanager vs Grafana Cloud free tier vs alternatives. How to route alerts to Telegram.
5. Error tracking: Sentry (self-hosted vs SaaS free tier) vs GlitchTip.

## T9. Secrets & security
1. Storing broker API keys, TOTP seeds, the Anthropic API key and DB passwords: AWS SSM Parameter Store (SecureString) vs Secrets Manager vs sops+age vs 1Password/Bitwarden CLI. Cost and fit for one user; how to inject into docker-compose services without writing them to disk.
2. Encrypting the daily broker access token at rest (cryptography Fernet vs AES-GCM), key storage, and wiping at end of day.
3. Hardening the execution EC2 node: SSH vs SSM Session Manager vs Tailscale, security groups, IMDSv2, unattended upgrades, minimal container images (distroless vs python-slim), running as non-root.
4. Secret scanning in git (gitleaks vs detect-secrets vs trufflehog).

## T10. Containers, CI/CD & environments
1. Dockerfile best practices for uv-based Python apps (multi-stage, cache mounts, slim vs distroless, separate images for execution vs research node so torch is excluded from execution).
2. docker-compose (v2) layout for postgres+pgvector, redis, prometheus, grafana, engine, api, bot; healthchecks and dependency ordering.
3. GitHub Actions: matrix, uv caching, service containers for Postgres/Redis in integration tests, per-phase gate jobs, and a deploy job that refuses to run during Indian market hours (08:00–16:00 IST on trading days).
4. Environment separation: dev / paper / prod configs and how to make it impossible for dev to send live orders.

## T11. Testing infrastructure
1. pytest + pytest-asyncio (current mode recommendations, anyio alternative), hypothesis strategies for OHLCV series, time-machine vs freezegun (async support, speed), respx vs pytest-httpx for mocking httpx; how to mock curl_cffi sessions.
2. testcontainers-python vs docker-compose service containers for Postgres/Redis integration tests.
3. Golden-file (snapshot) testing libraries (syrupy, inline-snapshot) for recorded exchange/broker payloads.
4. pytest-benchmark or alternatives for latency regression tests in CI.
5. Coverage tooling and enforcing per-package thresholds (e.g. 90% for risk/execution/smc).

## T12. AI coding-assistant rules (CLAUDE.md)
1. Current best practices (2025–2026) for writing repository instruction files for AI coding agents (CLAUDE.md, AGENTS.md, .cursorrules): what to put in, length, how to reference config instead of duplicating numbers, how to encode architectural laws and phase gates, what tends to be ignored by agents.
2. Give a recommended CLAUDE.md skeleton for this project.

## T13. Reference architectures to learn from
Study these and extract concrete, reusable patterns for this system's foundation (clock abstraction, event bus, order/instrument modelling, money types, config, persistence, live/backtest parity). For each, list what to adopt, what to avoid, and whether to use the library directly or only learn from it:
- NautilusTrader (Rust/Python; is it viable as the core engine for an NSE broker integration instead of building custom? What would an Indian broker adapter require?)
- QuantConnect LEAN, vectorbt / vectorbt PRO, backtrader, zipline-reloaded, freqtrade (ops, config, dry-run patterns), hummingbot.
- Any open-source projects specifically targeting Indian brokers (e.g. OpenAlgo, jugaad-data, nsepython, NSE-related libraries): maturity, licence, maintenance, and whether to depend on them.

# OUTPUT FORMAT (strict)
1. **Executive summary** (≤ 15 bullets): the final stack decisions.
2. **Topic sections T1–T13**, each with (a)–(f) as described.
3. **Final decision register** as one markdown table: `Topic | Decision | Package==Version | Release date | Why | Alternatives rejected | Confidence (High/Med/Low)`.
4. **Pinned dependency list** split into groups: `core`, `execution-node`, `research-node`, `dev/test`. Use the format `package==x.y.z  # release date, reason`.
5. **Ready-to-use files** as full code blocks: `pyproject.toml` (tool configs included), `.pre-commit-config.yaml`, `importlinter` contracts, `docker-compose.yml`, `Dockerfile` (execution + research targets), GitHub Actions workflow, `structlog` setup module, `Clock` protocol + RealClock/SimClock, `rules_for(date)` loader with pydantic models, audit-log DDL + writer, health/halt module, skeleton CLAUDE.md.
6. **Risks & open questions**: anything you could not verify, conflicting sources, or decisions that depend on my choices.
7. **Sources**: numbered list of every URL used, with access date. Prefer official docs, PyPI, GitHub releases/issues, and AWS docs. Mark blog/forum sources as secondary.

# RULES
- Be decisive: one recommendation per question, with reasons. No "it depends" without then choosing.
- Optimise for correctness and operational simplicity for a single developer, not for scale.
- Flag anything deprecated, abandoned (no release in 12+ months) or licence-changed.
- Never fabricate versions, URLs, APIs or benchmark numbers. Mark uncertain items as UNVERIFIED.

===== END PROMPT 0A =====
```

---

## PROMPT 0B — Regulatory, Tax, Timing & Broker-Limit Verification

```text
===== BEGIN PROMPT 0B =====

# ROLE
You are an Indian capital-markets compliance analyst and market-microstructure researcher. Your job is **fact verification against primary sources**, not opinion. An automated intraday trading system for NSE will hard-code the values you confirm. A wrong value causes rejected orders, wrong position sizing, or regulatory breaches, so precision and citations matter more than coverage.

# DATE
Today is late November 2026. Report the value **currently in force** and the **history of changes since 1 Jan 2024** (with effective dates), so backtests can apply the rule that was in force on each historical date.

# CONTEXT
The system trades for the **owner's personal account only**, through a broker API. It is a self-written, white-box algo below 10 orders/second. It trades NSE cash equities intraday (MIS) first, and later equity F&O. An earlier AI-generated report made the claims below. Several may be outdated, imprecise or wrong. Verify each one.

# SOURCE HIERARCHY (use in this order; always cite)
1. SEBI circulars / master circulars (sebi.gov.in), NSE circulars (nseindia.com → Resources → Exchange Communication / Circulars), NSE Clearing circulars, Finance Act / CBDT / Gazette notifications, Indian Stamp Act schedule.
2. Official broker documentation: API docs, changelogs, support/FAQ pages, brokerage/charges pages (Zerodha, Dhan, FYERS, Angel One, Upstox, Groww).
3. Reputable secondary sources (Zerodha Varsity, Moneycontrol, Economic Times, Business Standard), only to locate primary sources or when no primary source exists. Mark these as SECONDARY.
Give the circular number, date and URL for each finding. If you cannot find a primary source, say so explicitly.

# CLAIMS TO VERIFY
For each claim, report: **Verdict** (CONFIRMED / PARTIALLY CORRECT / INCORRECT / UNVERIFIABLE) · **Correct current value** · **Effective date(s) and change history since 2024** · **Primary source(s)** · **Implementation notes** (edge cases, broker-specific behaviour) · **Confidence**.

## A. SEBI retail algorithmic trading framework
V01. SEBI circular SEBI/HO/MIRSD/MIRSD-PoD/P/CIR/2025/0000013 dated 4 Feb 2025 ("Safer participation of retail investors in algorithmic trading") is mandatory for all brokers from **1 April 2026** (via a later circular cited as …/CIR/2025/132). Give the full timeline of extensions and phased go-live.
V02. Static IP rules: API order placement, modification and cancellation only from a registered static IPv4; one primary + one optional secondary IP; IP changes allowed at most **once per calendar week**. Is IPv6 allowed? Can family members share an IP? What about cloud VPS IPs?
V03. Read-only API calls (market-data WebSockets, historical data, quotes, portfolio) do **not** require the static IP, for Dhan, Angel One, Zerodha, Upstox and FYERS each.
V04. The **10 orders-per-second** threshold below which a self-developed personal algo needs no separate exchange registration / Algo ID; how it is measured (per exchange? per segment? per client?); what happens above it; how "tech-savvy retail investor" algos are tagged; the exchange-provided generic algo ID for API orders below the threshold.
V05. Daily session expiry and mandatory daily login with 2FA/TOTP for API access. Is **automating the login (including TOTP generation) permitted** under SEBI rules, and under each broker's API terms (Zerodha Kite Connect, Dhan, FYERS, Angel SmartAPI, Upstox)? Quote the relevant terms.
V06. NSE circular NSE/MSD/67753 (29 Apr 2025) and related: are **market orders prohibited for API/algo orders**? Exact rule, and how each broker handles it (reject vs convert to Market Price Protection (MPP) / limit-with-protection). Also IOC orders, SL-M orders and SL-limit orders via API: which are allowed per broker?
V07. White-box vs black-box algo classification, and what registration (Research Analyst, empanelment) applies if an algo is offered to others. Confirm that personal-use code needs no registration.
V08. Kill-switch requirements for brokers/exchanges, and whether brokers expose a client-triggerable kill switch via API (Dhan `/killswitch`?).
V09. NSE implementation standards circular NSE/INVG/67858 (5 May 2025): summarise the requirements relevant to a retail API user.

## B. NSE Closing Auction Session (CAS) and market timings
V10. A Closing Auction Session for F&O-eligible cash-market stocks effective **3 August 2026** (circular cited as "Ref. No. 74/2026"). Verify the effective date and the exact timetable: end of continuous trading (claimed 15:15), the reference price calculation (claimed 15:00–15:15 VWAP), order entry, order modification, cancellation, random closure, equilibrium/close time (claimed 15:35?), the price band during CAS (claimed ±3% of the reference price), and what happens to pending orders at the transition (claimed: SL/SL-M, iceberg, and limit orders outside the band are cancelled). Is it only F&O-eligible stocks? Do MIS/intraday positions need different handling? Are market orders allowed in CAS?
V11. Non-F&O cash stocks: does continuous trading still end at 15:30, with the closing price from 15:00–15:30 VWAP?
V12. Equity derivatives: is trading extended to **15:40**, with the closing price from a 15:10–15:40 VWAP? Effective date?
V13. Pre-open session timings (09:00–09:08 order entry, 09:08–09:15 matching/buffer): any changes in 2025–26? Is the pre-open now applicable to F&O as well?
V14. Broker intraday (MIS) auto-square-off times after CAS: Zerodha, Groww, Dhan, Upstox, FYERS, Angel One, separately for (i) F&O-eligible/CAS stocks, (ii) non-F&O cash stocks, (iii) equity F&O MIS. Claimed: Groww 15:05 and Zerodha 15:12 for CAS stocks; 15:20/15:25 for non-CAS; Zerodha F&O 15:26. Give each broker's current published times and any auto-square-off charges.

## C. Equity derivatives rules (needed later for F&O)
V15. Lot sizes from the January 2026 series: NIFTY = 65, BANKNIFTY = 30? Also FINNIFTY and MIDCPNIFTY. The lot-size revision methodology and schedule (how often NSE revises).
V16. Minimum contract value of ₹15 lakh for index derivatives (SEBI Oct 2024 circular) and its current status.
V17. Weekly expiry: only one weekly index expiry per exchange; NSE's is **Nifty 50 on Tuesday**; Bank Nifty monthly on the last Tuesday. Effective dates of the Thursday→Tuesday change.
V18. Upfront collection of option premium from buyers (from 1 Feb 2025), removal of calendar-spread margin benefit on expiry day, and the extra 2% ELM on short index options on expiry day. Confirm the dates.

## D. Transaction costs (taxes and charges)
For each item, give the rate **and the exact base it applies to** (buy/sell side, turnover vs premium vs intrinsic value), plus the effective date. Where possible, give a worked example from a broker's official brokerage calculator.
V19. STT: equity delivery 0.1% both sides; equity intraday 0.025% sell side; futures **0.05% sell** (claimed raised from 0.02% effective 1 Apr 2026, Union Budget 2026); options **0.15% of premium on sell** (claimed raised from 0.1%); options exercised: STT on intrinsic value (rate?). Provide the Finance Act reference.
V20. NSE exchange transaction charges (current): equity cash (claimed 0.00307%), futures (claimed 0.00183%), options (claimed 0.03553% of premium). Give the circular and effective date of the latest revision. Note whether NSE uses a flat or slab structure now.
V21. SEBI turnover fee: ₹10 per crore (0.0001%)? Any 2025–26 change?
V22. Stamp duty: delivery 0.015%, intraday 0.003%, futures 0.002%, options 0.003%, buy side only. Confirm it is still collected centrally by exchanges/depositories.
V23. GST: 18% on (brokerage + exchange transaction charge + SEBI fee). Is GST also levied on other components (e.g. IPFT, clearing charges)? Is there an NSE IPFT charge or clearing charge that brokers pass on separately?
V24. Broker brokerage for intraday/F&O and API, current as of Nov 2026: Zerodha (0.03% or ₹20; any ₹40 rule for F&O traders with a cash-collateral shortfall from Apr 2026?), Dhan, FYERS, Angel One, Upstox (₹10/order API promo until 31 Dec 2026?), Groww. Any API subscription fees (Kite Connect ₹500/month? Dhan Data API ₹499/30 days?).
V25. How intraday equity trades are netted for STT/stamp duty/charges at end of day (EOD netting per scrip): the rules as stated by exchanges/brokers, and how contract notes present them.
V26. DP charges: not applicable to intraday; confirm.

## E. Market microstructure facts
V27. **NSE tick size schedule**: the current price-band-based tick sizes for equity cash (e.g. ₹0.01 below a threshold, ₹0.05 above?) with the circular number and effective date. Does it also apply to F&O? Is tick_size present in broker instrument masters?
V28. Daily price bands / circuit filters: how bands are set for F&O vs non-F&O stocks (F&O stocks have dynamic bands?). Where NSE publishes them daily (file URL and format). Are orders outside the band rejected?
V29. MIS leverage: is it per-stock (VaR + ELM based, capped at 5×)? How do brokers expose per-stock intraday margin via API?
V30. Order-to-trade-ratio penalties or messaging-rate charges applicable to retail API users, if any.

## F. Broker API limits & capabilities (verify from official API docs and changelogs)
For **Zerodha Kite Connect, DhanHQ, FYERS API v3, Angel One SmartAPI, Upstox API v2/v3**, give a table of:
order rate limit (per second / minute / hour / day), modification limits per order and per hour, quote/historical-data rate limits, WebSocket symbol limits and depth levels, historical intraday data availability (how many days of 1-minute data, expired F&O data), order-update WebSocket availability, MPP/market-protection support, client kill-switch API, static-IP registration process, the session/token lifecycle, and any penalties (e.g. the claimed FYERS rule "3 per-minute breaches = blocked for the rest of the day", and the Angel One 1,000/hour cap returning HTTP 403).
Specifically verify these claims:
- Kite: max 25 modifications per order; quote 1 req/s; historical 3 req/s; WebSocket 3,000 instruments, 5-level depth.
- DhanHQ "v2.6 (Aug 2026)": CAS Live Feed WebSocket, /data/technical, /data/newsheadline, /killswitch, Expired Options API; 10 orders/s and 7,000 orders/day; 5,000 instruments across 5 sockets; 20-depth (50 symbols/conn) at wss://depth-api-feed.dhan.co/twentydepth; 200-depth (1 symbol/conn) at wss://full-depth-api.dhan.co/twohundreddepth; Data API 5 req/s, 100,000/day.
- FYERS v3: `isCasEligible` flag in the symbol master and CAS status values (CTS_CLOSE, CAS_START, CAS_MKT_ORD_RESTRICT, CAS_END); /api/v3/orders/async; Standard 10/s, 200/min, 5,000/day; Data WebSocket 100 symbols on Standard vs 5,000 on Prime.
- Angel One SmartAPI: 9 req/s combined place/modify/cancel; 1,000/hour; token expiry at midnight; historical limited to 500 candles/request.
- Upstox: published latency (<45 ms orders), funds service offline 00:00–05:30 IST, v3 candle intervals, expired F&O candle API.

## G. NSE website data endpoints (status check)
V31. Are these nseindia.com endpoints live, and what do they return: `/api/market-data-pre-open?key=FO`, `/api/corporate-announcements?index=equities&from_date=…&to_date=…`, `/api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolData…`, `getSymbolDerivativesData`, `getOptionChainData`, `/api/fiidiiTradeReact`, and the archive CSV `archives.nseindia.com/content/nsccl/fao_participant_oi_{DDMMYYYY}.csv`? Are `/api/equity-stockIndices` and `/api/quote-equity` retired?
V32. What do NSE's website **terms of use** say about automated access/scraping? Does NSE offer an official paid data feed or API for retail (e.g. via NSE Data & Analytics) for corporate announcements, pre-open data and participant OI? Rough pricing if public.
V33. Better-supported alternatives for each dataset (broker APIs, BSE APIs, official RSS/XBRL feeds for corporate filings).

## H. Holidays & calendar
V34. Where NSE publishes the official trading holiday list for 2026 and 2027 (equity, F&O, currency, commodity), the format, and when the next year's list is usually released. List the remaining 2026 holidays and the 2027 holidays if published. Muhurat trading date and timing for 2026.

## I. Taxation of trading income (for the ledger)
V35. Income-tax treatment of intraday equity (speculative business income) vs F&O (non-speculative business income); turnover calculation method for tax audit (ICAI guidance note), audit thresholds; how STT is treated. Brief and with sources. Not tax advice; it is only for designing the ledger export.

# OUTPUT FORMAT (strict)
1. **Executive summary**: the 10 most important corrections to the claims above.
2. **Verification table**: `ID | Claim | Verdict | Correct current value | Effective date | Change history (2024→now) | Primary source (circular no. + date + URL) | Confidence`.
3. **Detailed findings per section A–I** with quotes (≤ 2 sentences each) from primary sources.
4. **Machine-readable output**: a YAML block in exactly this shape, so it can become `config/market_rules.yaml`:
   ```yaml
   rule_sets:
     - effective_from: "YYYY-MM-DD"
       effective_to: null            # or date
       source_refs: ["<circular id>", "..."]
       sessions:
         pre_open: {start: "09:00", order_entry_end: "09:08", end: "09:15"}
         cash_fo_eligible: {cts_end: "15:15", cas_ref_vwap: ["15:00","15:15"], cas_close: "15:35", cas_band_pct: 3.0}
         cash_non_fo: {cts_end: "15:30", close_vwap: ["15:00","15:30"]}
         derivatives: {end: "15:40", close_vwap: ["15:10","15:40"]}
       costs:
         equity_intraday: {stt_sell: 0.00025, exch_txn: ..., sebi_fee: ..., stamp_buy: ..., gst: 0.18}
         futures: {...}
         options: {...}
       tick_size_bands: [{price_lt: ..., tick: ...}, ...]
       lot_sizes: {NIFTY: ..., BANKNIFTY: ...}
       algo: {ops_threshold: 10, market_orders_allowed: false, static_ip_changes_per_week: 1}
   broker_limits:
     zerodha: {...}
     dhan: {...}
     fyers: {...}
     angel: {...}
     upstox: {...}
   broker_mis_squareoff:
     zerodha: {cas_stocks: "HH:MM", non_fo: "HH:MM", fo_mis: "HH:MM"}
     ...
   ```
   Use one rule-set entry per period whenever any value changed since 1 Jan 2024. Put `null` and add a comment where a value is unverified.
5. **Unverifiable or conflicting items**: what you could not confirm and what the most likely value is.
6. **Sources**: numbered, with URL, document date and access date. Mark PRIMARY or SECONDARY.

# RULES
- Do not rely on the claims above as evidence; they are what is being tested.
- Never invent circular numbers, dates or URLs. If not found, write "NOT FOUND".
- Prefer the most recent circular when sources conflict, and say which one supersedes which.
- Be exact with units (percent vs fraction, per crore, buy vs sell side).

===== END PROMPT 0B =====
```

---

## What to hand back

When the reports are done, give me both of them. I'll then:
1. Fold the confirmed values into `config/market_rules.yaml` and `docs/verification/VERIFICATION_LOG.md`.
2. Update the plan wherever the research changes a decision (stack, versions, timings).
3. Implement Phase 0 against the pinned stack.
