# D03: Upstox setup-day checks (you run these; about 15 minutes, ₹0)

> **Status 2026-11-28:** token, FII/DII and quotes V3 verified (closed market). Only step 2
> (live pre-open values between 09:08 and 09:12 IST) is still open.

**Why:** some Upstox field names are only documented, not confirmed. These are the pre-open
`total_sell_quantity`, the previous-close field, and whether the Analytics Token covers
quotes V3. Until these checks are done, the pre-open imbalance and parts of the
gap check stay `None` (reported in `missing_inputs`), and the system never invents them.

## 1. Get the free Analytics Token

Upstox Developer Console → create an app → **Analytics Token** (read-only, 1-year validity).
Put it in your sops secrets as `TRADEASSIST_UPSTOX_ANALYTICS_TOKEN`. Never paste it in chat
or commit it.

## 2. Run the capture between 09:08 and 09:12 IST on a trading day

```bash
just with-secrets uv run python scripts/capture_upstox_fixtures.py
```

It saves `tests/golden/upstox/{fii,dii,quotes}.json` (market data only) and prints which
documented fields were present.

## 3. Hand back

Tell me the printed `present=` / `missing=` lines, or commit the three JSON files. I'll
switch the Upstox tests to the real captures and fix any field names that differ.

## Also on setup day (LLM free tiers, optional)

* **Groq** (free): create a key at console.groq.com → `TRADEASSIST_GROQ_API_KEY`. Check that
  the model in `config/llm.toml` (`openai/gpt-oss-120b`) is listed; edit it if not.
* **Gemini** (free tier): AI Studio key → `TRADEASSIST_GEMINI_API_KEY`; check the model ID.
* **Ollama** (local, already installed): `ollama pull qwen3:4b` (~2.5 GB). If RAM is tight,
  set `model = "llama3.2"` in `config/llm.toml`; that one already ran the live smoke test.
