# TradeAssist — agent rules

Personal-use, single-user NSE India **intraday** trading system (codename nse-alpha-engine).
Full design: `docs/IMPLEMENTATION_PLAN.md`. Research inputs: `docs/research-reports/`.
Solo developer, **zero budget** (₹0/month): prefer free/open-source/free-tier everything.

## Verify before calling work done
```
uv run ruff check . && uv run ruff format --check .
uv run mypy                                   # strict, pydantic plugin
uv run lint-imports                           # architecture contracts
uv run python scripts/ast_guardrails.py src   # wall clock + MARKET bans
uv run pytest -m "not integration and not benchmark"
uv run pytest -m integration                  # needs `just up` (Colima + compose.dev.yml)
just cov-gate                                 # per-package coverage thresholds (95/85/80)
```
(`just check` runs all of these.)

## Architecture (enforced by import-linter)
`src/tradeassist/`: `apps → adapters → infrastructure → application → domain → config → core`.
- `domain/` is pure logic (no I/O). `research/` (RAG, LLM, scraping-free ingestion, backtests)
  is never imported by execution code (`apps/execution`, `domain`, `application`, `core`, `config`).
- The LLM never does maths and is never on the live trading path.

## Domain invariants (with the required replacement)
- **Time:** never `datetime.now()`, `date.today()`, `time.time()`, `time.monotonic()` (even
  `datetime.now(UTC)`). Inject `tradeassist.core.clock.Clock`; use `clock.now_utc()/now_ist()`,
  `clock.monotonic_ns()` for limiters/timeouts. All datetimes are timezone-aware; sessions in IST.
- **Money:** prices, fills, balances are **integer paise** (`domain.money.Paise`). Never float.
  `Decimal` only inside the statutory-charge calculator. Tick from the instrument master;
  `MarketRuleVersion.tick_for_price` is only a fallback/validator.
- **Orders:** never MARKET orders (NSE/MSD/67753). Use LIMIT / SL-LIMIT via `marketable_limit`.
  Client order rate ≤ 8/s (exchange threshold 10).
- **Regulated values** (session times, closing auction, tick bands, STT/charges, algo limits)
  come only from `config/market_rules.yaml` via `MarketRulesRegistry.for_date(day)`. To change
  a rule, add a new effective-dated version; never edit past versions.
- **Calendar:** `config/nse_calendar_overrides.yaml`. Live trading only on years marked
  `confirmed: true` (NSE circular entered) and never in special sessions.
- **YAML:** only `ruamel.yaml` YAML 1.2 (`config.market_rules.parse_yaml_text`). PyYAML is
  banned (YAML 1.1 turns `15:15` into 915).
- **Polars 2.x:** lazy joins/group_by don't preserve row order. Always sort explicitly,
  `maintain_order=True`, final `.sort("symbol")`.
- **Data sources:** never scrape `www.nseindia.com` or `api.bseindia.com` (terms forbid it).
  Use broker APIs (Upstox data), NSE `nsearchives` published files, NSE/BSE official RSS.
- **Secrets:** never read `.env` files or log tokens; secrets come from sops/age-decrypted
  files in `/run/tradeassist-secrets` (named `TRADEASSIST_<FIELD>`). Live broker adapters must
  call `config.settings.require_live_trading(settings)`.

## Working style
- Write tests first from the phase's test list in the plan; keep phases gated.
- Complete, type-annotated code only. No `TODO`/`FIXME` (ruff TD/FIX rules).
