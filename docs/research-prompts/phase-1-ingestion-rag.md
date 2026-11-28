# Phase 1: Chunked Research Prompts (parallel agents + 1 compiler)

> **Updated 2026-11-28 after the 0B verification:** NSE's website ToS forbids scraping, so these prompts target compliant sources. The pre-open now ends at 09:12 (random close 09:08–09:10, matching 09:10–09:12). If you already ran chunk 1A or 1B with the old wording, re-run only those two.

**Phase 1 scope** (from `docs/IMPLEMENTATION_PLAN.md`): pre-market ingestion (08:00–09:12 IST), compliant NSE data acquisition (broker APIs + official RSS/archive files), corporate filings and PDFs, FII/DII and participant OI, hybrid RAG over filings, and LLM catalyst scoring into a cached `CatalystRegimeScorecard`.

## How to run this

1. Open **6 separate agent chats** (Gemini, ChatGPT, Claude, or a mix; normal web-search mode is enough, so you don't need Deep Research).
2. Paste **one chunk prompt per chat**: 1A, 1B, 1C, 1D, 1E, 1F. Each prompt is self-contained, with the shared context and output format repeated inside it. Run them all at the same time.
3. Save each answer as `docs/research-reports/phase-1/1A.md` … `1F.md`.
4. Open one more chat, paste the **COMPILE prompt** (at the bottom) and then all six reports. Save its output as `docs/research-reports/phase-1/phase-1-compiled.md`.
5. Hand the compiled report to me (Claude). The six raw reports are useful too, in case the compiler dropped something.

| Chunk | Topic | Why it's separate |
|---|---|---|
| **1A** | Compliant NSE / exchange data acquisition (broker APIs, RSS, archive files, timings) | Web and API facts |
| **1B** | Filing semantics, event-risk rules, FII/DII and pre-open signal design | Market-domain research |
| **1C** | PDF extraction, OCR, chunking, embeddings, hybrid retrieval on CPU | ML/IR tooling |
| **1D** | LLM catalyst scoring under a zero budget (cost, free options, prompts, evaluation) | LLM economics and design |
| **1E** | Pipeline engineering: orchestration, resilience, storage, testing | Software engineering |
| **1F** | **Zero-cost infrastructure and broker audit** (cross-cutting) | The zero-budget rule may change hosting and broker choices for the whole project |

Each chunk is capped at about 3,000 words, so it should run fast and cheaply.

---

## CHUNK 1A — NSE & Exchange Data Acquisition

```text
===== BEGIN CHUNK 1A =====
# SHARED CONTEXT (read first)
Project: "TradeAssist", a personal-use, single-user, AI-assisted INTRADAY trading system for NSE India cash equities (F&O stocks universe, about 200 symbols). Solo developer.
ZERO-BUDGET RULE: the owner cannot spend money on this project. Prefer free, open-source, self-hosted or free-tier options. For EVERY recommendation, state the monthly cost in ₹ (and USD). If something unavoidably costs money, say so clearly, give the cheapest paid option AND the best free alternative, and what is lost by going free. For free tiers, state the limits and whether they are permanent ("always free") or temporary credits/trials.
Hardware assumption: the developer's own computer (assume 8–16 GB RAM, no GPU) plus possibly one free-tier cloud VM.
COMPLIANCE RULE (verified Nov 2026): NSE's website Terms of Use prohibit scraping or automated access to www.nseindia.com (incl. its /api/* JSON endpoints). Prefer broker APIs, NSE's official RSS feeds (nsearchives.nseindia.com/content/RSS/…) and NSE's published archive files at polite rates for personal use. Do NOT recommend bypassing bot protection (Akamai, TLS impersonation).
Date: late November 2026. Prefer 2025–2026 sources. Give library versions with release dates. If you cannot verify something, write "UNVERIFIED". Never invent URLs, versions, endpoints or numbers.
Already-decided stack (do not re-debate unless it breaks the zero-budget rule): Python 3.14, uv, asyncio, pydantic v2, polars 2.x, msgspec/orjson, PostgreSQL 18 + pgvector 0.8 (halfvec), Valkey 8.1 (Redis-compatible cache), httpx (NSE website scraping is ruled out by its Terms of Use), structlog, pytest.
Architecture laws: the LLM never does math; LLM output is only enums and bounded numbers; the LLM is never on the live trading path; every AI step has a deterministic fallback.
Phase 1 goal: between 08:00 and 09:12 IST each trading day, collect NSE pre-open data, corporate announcements (+ PDF attachments), FII/DII flows and participant-wise OI; index filings for hybrid retrieval; and score each F&O stock into a cached "CatalystRegimeScorecard" (direction enum, confidence 0–1, event-risk veto flag, FII regime enum, cited filing IDs, 280-char rationale).

# OUTPUT FORMAT (strict; about 3,000 words max; be decisive; no long introductions)
## 1. Key decisions (≤ 10 bullets)
## 2. Findings: one subsection per question (Q1, Q2, …), each with: answer, recommendation, alternatives considered, monthly cost (₹), pitfalls, source refs [n]
## 3. Decision rows (markdown table): | ID | Topic | Decision | Package==version (release date) or service/URL | Monthly cost (₹) | Confidence H/M/L | Sources |   (use IDs 1A-01, 1A-02, …)
## 4. Snippets (only those requested below)
## 5. Open questions & UNVERIFIED items
## 6. Sources (numbered; URL; document date; PRIMARY or SECONDARY)

# YOUR CHUNK: 1A — NSE & exchange data acquisition
Q1. REFERENCE ONLY (we will not scrape these; we need to know what data exists so we can find compliant equivalents): for each NSE website endpoint below, report its status as of Nov 2026 (live / changed / retired), the key response fields, whether cookies are needed, and any observed rate limits:
  /api/market-data-pre-open?key=FO · /api/corporate-announcements?index=equities&from_date=DD-MM-YYYY&to_date=DD-MM-YYYY · /api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolData&marketType=N&series=EQ&symbol=X · functionName=getSymbolDerivativesData · functionName=getOptionChainData · /api/fiidiiTradeReact · /api/holiday-master?type=trading · /api/event-calendar (or the current board-meeting/results calendar endpoint) · archives.nseindia.com/content/nsccl/fao_participant_oi_DDMMYYYY.csv. Are /api/equity-stockIndices and /api/quote-equity retired?
Q2. NSE's official public files and feeds: Online_announcements.xml and Corporate_action.xml RSS (fields, update frequency, how far back, links to attachment PDFs), and nsearchives.nseindia.com archive files. Can they be fetched with a plain HTTP client (no browser impersonation) from home and from cloud IPs (AWS, Oracle Cloud, GCP)? Safe request rates. Evidence from GitHub issues and forums.
Q3. NSE's website Terms of Use forbid automated access to the website. Does that restriction also cover the RSS feeds and nsearchives.nseindia.com archive files (quote the relevant terms if any)? Is there any free or low-cost official NSE licence for personal, non-redistributed use? Give a practical risk assessment for low-volume personal use of the RSS and archive files.
Q4. BSE as an alternative or backup: BSE corporate announcements API (api.bseindia.com) endpoints, free or not, coverage vs NSE for F&O companies, publish latency, anti-bot measures.
Q5. Which Indian broker APIs give, FREE of charge, data equivalent to the above: pre-open/IEP quotes, corporate announcements/news headlines, FII/DII figures? (Upstox, Dhan, FYERS, Angel One, Zerodha, Kotak Neo, Shoonya/Finvasia, Flattrade.) Note which features are paid.
Q6. Open-source libraries: `nse` (BennyThadikaran/NseIndiaApi), `jugaad-data`, `nsepython`, `nselib`, others. For each: last release, licence, maintenance, endpoints covered, async support, and whether to depend on it or re-implement a minimal client.
Q7. Archive files useful for Phase 1: participant-wise OI, FII derivatives statistics, F&O ban list (fo_secban), security-wise price bands, bulk/block deals, ASM/GSM lists. Give the URL patterns, formats and publish times (IST).
Q8. Data freshness timeline: at what IST time each dataset becomes available (pre-open results after the 09:10–09:12 matching, FII/DII provisional figures, participant OI, overnight announcements), so a pipeline running 08:00–09:12 knows which data is from "today" vs "yesterday". Also: which COMPLIANT source gives FII/DII cash-flow figures (broker API, archive file, or none)?
Snippets requested: (a) a source catalogue table (dataset | compliant source/URL | method | auth | publish time IST | format | free? | ToS risk); (b) a minimal async httpx fetcher for the RSS feed + one archive CSV with polite rate limiting and caching (≤ 40 lines).
===== END CHUNK 1A =====
```

---

## CHUNK 1B — Filing Semantics, Event-Risk Rules & Flow Signals

```text
===== BEGIN CHUNK 1B =====
# SHARED CONTEXT (read first)
Project: "TradeAssist", a personal-use, single-user, AI-assisted INTRADAY trading system for NSE India cash equities (F&O stocks universe, about 200 symbols). Solo developer.
ZERO-BUDGET RULE: the owner cannot spend money on this project. Prefer free, open-source, self-hosted or free-tier options. For EVERY recommendation, state the monthly cost in ₹ (and USD). If something unavoidably costs money, say so clearly, give the cheapest paid option AND the best free alternative, and what is lost by going free. For free tiers, state the limits and whether they are permanent ("always free") or temporary credits/trials.
Hardware assumption: the developer's own computer (assume 8–16 GB RAM, no GPU) plus possibly one free-tier cloud VM.
COMPLIANCE RULE (verified Nov 2026): NSE's website Terms of Use prohibit scraping or automated access to www.nseindia.com (incl. its /api/* JSON endpoints). Prefer broker APIs, NSE's official RSS feeds (nsearchives.nseindia.com/content/RSS/…) and NSE's published archive files at polite rates for personal use. Do NOT recommend bypassing bot protection (Akamai, TLS impersonation).
Date: late November 2026. Prefer 2025–2026 sources. If you cannot verify something, write "UNVERIFIED". Never invent URLs, numbers or study results.
Architecture laws: the LLM never does math; LLM output is only enums and bounded numbers; the LLM is never on the live trading path; every AI step has a deterministic fallback. Deterministic rules are preferred wherever they work.
Phase 1 goal: between 08:00 and 09:12 IST each trading day, collect NSE pre-open data, corporate announcements (+ PDFs), FII/DII flows and participant-wise OI; and score each F&O stock into a cached "CatalystRegimeScorecard": catalyst_direction ∈ {STRONG_BULLISH, MILD_BULLISH, NEUTRAL, MILD_BEARISH, STRONG_BEARISH, TOXIC_NO_TRADE}, catalyst_confidence 0–1, event_risk_veto bool, fii_participant_regime ∈ {RISK_ON, NEUTRAL, RISK_OFF}, cited_filing_ids, summary_rationale ≤ 280 chars. The scorecard feeds an intraday stock screener and a trade-scoring step (max 20 of 100 points come from it).

# OUTPUT FORMAT (strict; about 3,000 words max; be decisive; no long introductions)
## 1. Key decisions (≤ 10 bullets)
## 2. Findings: one subsection per question (Q1, Q2, …), each with: answer, recommendation, alternatives considered, monthly cost (₹), pitfalls, source refs [n]
## 3. Decision rows (markdown table): | ID | Topic | Decision | Package==version (release date) or service/URL | Monthly cost (₹) | Confidence H/M/L | Sources |   (use IDs 1B-01, 1B-02, …)
## 4. Snippets (only those requested below)
## 5. Open questions & UNVERIFIED items
## 6. Sources (numbered; URL; document date; PRIMARY or SECONDARY)

# YOUR CHUNK: 1B — Filing semantics, event-risk rules, FII/DII and pre-open signals
Q1. What announcement categories/subjects (the "desc"/"subject" taxonomy) does NSE actually use for corporate announcements? Map them to: Earnings/Results, Order Win/Contract, Regulatory action (SEBI/RBI/USFDA/CCI), Promoter pledge/encumbrance, Board meeting intimation, Block/Bulk deal, Auditor/KMP resignation, Credit rating change, M&A/Fund-raise, Litigation, Routine/Other. Propose keyword/regex rules for deterministic classification.
Q2. Evidence (India-specific preferred: academic papers, NSE/SEBI studies, practitioner research) on which announcement types cause significant price moves in the NEXT trading session, typical magnitude, and how fast the effect decays intraday. Which types should be HARD VETOES (don't trade the stock today) vs directional bias?
Q3. Free event-risk data sources with URLs, formats and update times: results/board-meeting calendar, F&O ban list, ASM/GSM/ESM surveillance lists, price-band revisions, corporate actions (ex-dates, splits, bonus), trading-window/insider items.
Q4. FII/DII cash flows and participant-wise OI (Client/DII/FII/Pro long/short in index futures, stock futures, options): how practitioners turn these into a market regime; any evidence of predictive value for next-day intraday direction or volatility. Propose a DETERMINISTIC formula for fii_participant_regime with concrete thresholds, and say how to back-test it cheaply.
Q5. Pre-open session (since 7 Sep 2026: 09:00–09:05 limit+market entry, 09:05–09:10 limit-only with a random close 09:08–09:10, matching 09:10–09:12; it also covers current-month futures): the meaning of fields (IEP/equilibrium price, final quantity, total buy/sell quantity, change %), and which broker APIs expose them; how gap % and buy/sell imbalance are used for intraday stock selection; pitfalls (cancellations before the random close, illiquid stocks, unreliable IEP).
Q6. Propose a refined CatalystRegimeScorecard: keep, change or add fields, with reasons. Propose the full list of deterministic veto rules (e.g., results due today, auditor resignation, SEBI order, F&O ban, ASM stage) and the rules that should override any LLM output.
Q7. Corporate filing formats in practice: share of PDFs that are scanned images vs text, availability of XBRL for financial results (NSE XBRL), regional-language filings, attachment sizes. What this implies for the extraction pipeline.
Snippets requested: (a) a category→rule table (NSE subject pattern → our category → veto/bias/ignore); (b) pseudo-code for fii_participant_regime.
===== END CHUNK 1B =====
```

---

## CHUNK 1C — Document Processing & Hybrid Retrieval (CPU, free)

```text
===== BEGIN CHUNK 1C =====
# SHARED CONTEXT (read first)
Project: "TradeAssist", a personal-use, single-user, AI-assisted INTRADAY trading system for NSE India cash equities (about 200 F&O stocks). Solo developer.
ZERO-BUDGET RULE: the owner cannot spend money on this project. Prefer free, open-source, self-hosted or free-tier options. For EVERY recommendation, state the monthly cost in ₹ (and USD). If something unavoidably costs money, say so clearly, give the cheapest paid option AND the best free alternative, and what is lost by going free. Check licences (flag AGPL/GPL/non-commercial).
Hardware assumption: the developer's own computer (assume 8–16 GB RAM, NO GPU) plus possibly one free-tier ARM cloud VM (e.g., 4 cores / 24 GB). Everything must run on CPU.
COMPLIANCE RULE (verified Nov 2026): NSE's website Terms of Use prohibit scraping or automated access to www.nseindia.com (incl. its /api/* JSON endpoints). Prefer broker APIs, NSE's official RSS feeds (nsearchives.nseindia.com/content/RSS/…) and NSE's published archive files at polite rates for personal use. Do NOT recommend bypassing bot protection (Akamai, TLS impersonation).
Date: late November 2026. Prefer 2025–2026 sources. Give library versions with release dates. If you cannot verify something, write "UNVERIFIED". Never invent benchmark numbers.
Already-decided stack: Python 3.14, uv, asyncio, pydantic v2, polars 2.x, PostgreSQL 18 + pgvector 0.8 (halfvec, HNSW available), Valkey 8.1, pytest. Embedding baseline proposed: BAAI/bge-large-en-v1.5 (1024-dim); BM25 baseline: rank_bm25; fusion: Reciprocal Rank Fusion (k=60).
Workload: about 100–300 NSE corporate filings per day (mostly 1–5 page PDFs, some long), retrieval always filtered by stock symbol and a 36-hour time window, so each query searches a small subset. Total corpus grows to roughly 50k–500k chunks per year.

# OUTPUT FORMAT (strict; about 3,000 words max; be decisive; no long introductions)
## 1. Key decisions (≤ 10 bullets)
## 2. Findings: one subsection per question (Q1, Q2, …), each with: answer, recommendation, alternatives considered, monthly cost (₹), licence, pitfalls, source refs [n]
## 3. Decision rows (markdown table): | ID | Topic | Decision | Package==version (release date) | Monthly cost (₹) | Confidence H/M/L | Sources |   (use IDs 1C-01, 1C-02, …)
## 4. Snippets (only those requested below)
## 5. Open questions & UNVERIFIED items
## 6. Sources (numbered; URL; document date; PRIMARY or SECONDARY)

# YOUR CHUNK: 1C — Document processing & hybrid retrieval
Q1. PDF text + table extraction in 2026: PyMuPDF (AGPL), pypdfium2, pdfplumber, docling (IBM), unstructured, marker, MinerU, others. Compare quality on financial/regulatory PDFs, CPU speed (pages/sec), memory, licence, maintenance. Recommend one primary and one fallback.
Q2. Free OCR for scanned filings: Tesseract 5, PaddleOCR, RapidOCR, docTR, docling's OCR, EasyOCR. CPU speed and accuracy; how to detect that a PDF needs OCR; Hindi/regional language support.
Q3. Chunking for short regulatory filings vs long reports: heading/section-aware vs fixed tokens; recommended sizes and overlap; keeping tables intact; which metadata to store per chunk.
Q4. Embedding model on CPU, free: bge-large-en-v1.5 vs bge-m3 vs bge-base / bge-small, e5-large-v2 / multilingual-e5, gte, nomic-embed, snowflake-arctic-embed, jina, mxbai. Compare retrieval quality (MTEB retrieval scores; any finance-domain results), dimensions, CPU throughput (chunks/sec), RAM, quantized ONNX / fastembed / int8 options. Is 1024-dim worth it at our scale, or is a smaller model good enough?
Q5. Sparse/keyword retrieval: rank_bm25 vs bm25s vs PostgreSQL full-text search (tsvector/ts_rank) vs ParadeDB pg_search (check licence) vs SPLADE. Recommend for our scale and the symbol+time filter.
Q6. Hybrid fusion: RRF (k=60) vs weighted score fusion. Is a free cross-encoder reranker (bge-reranker-v2-m3, ms-marco MiniLM) worth the CPU time here?
Q7. pgvector: with the symbol + 36-hour filter leaving only a few dozen chunks per query, is an HNSW index even needed, or is exact (sequential) search on the filtered subset better? Recommend index settings either way (halfvec, HNSW m / ef_construction, iterative scan).
Q8. Cheap retrieval evaluation: how to build a small labelled set (e.g., 100 queries) by hand or semi-automatically; metrics (recall@k, MRR); free tools.
Snippets requested: (a) a recommended config block (extractor, OCR trigger rule, chunk sizes, embedding model, BM25 choice, fusion, k values); (b) a short Python sketch of hybrid retrieval with RRF over a symbol+time-filtered set (≤ 40 lines).
===== END CHUNK 1C =====
```

---

## CHUNK 1D — LLM Catalyst Scoring Under a Zero Budget

```text
===== BEGIN CHUNK 1D =====
# SHARED CONTEXT (read first)
Project: "TradeAssist", a personal-use, single-user, AI-assisted INTRADAY trading system for NSE India cash equities (about 200 F&O stocks). Solo developer.
ZERO-BUDGET RULE: the owner cannot spend money on this project. Prefer free options. For EVERY recommendation, state the monthly cost in ₹ (and USD). If something unavoidably costs money, say so clearly, give the cheapest paid option AND the best free alternative, and what is lost by going free. For free API tiers, state the rate limits, whether data is used for training, and whether the tier is permanent or a trial.
Hardware assumption: the developer's own computer (assume 8–16 GB RAM, NO GPU) plus possibly one free-tier ARM cloud VM (4 cores / 24 GB).
COMPLIANCE RULE (verified Nov 2026): NSE's website Terms of Use prohibit scraping or automated access to www.nseindia.com (incl. its /api/* JSON endpoints). Prefer broker APIs, NSE's official RSS feeds (nsearchives.nseindia.com/content/RSS/…) and NSE's published archive files at polite rates for personal use. Do NOT recommend bypassing bot protection (Akamai, TLS impersonation).
Date: late November 2026. Prefer 2025–2026 sources. If you cannot verify something (prices, limits, model names), write "UNVERIFIED". Never invent prices or benchmark numbers.
Architecture laws: the LLM never does math; LLM output is only enums and bounded numbers validated by Pydantic; the LLM is never on the live trading path (it runs pre-market and on new filings, and results are cached); every LLM step has a deterministic fallback (NEUTRAL scorecard). Deterministic keyword rules run first; hard veto rules always override the LLM.
Task: for each F&O stock with new filings in the last 36 hours (about 20–80 stocks per day; about 50–300 filings per day, mostly 1–5 pages), read the retrieved filing chunks and output: catalyst_direction ∈ {STRONG_BULLISH, MILD_BULLISH, NEUTRAL, MILD_BEARISH, STRONG_BEARISH, TOXIC_NO_TRADE}, catalyst_confidence 0–1, event_risk_veto bool, cited_filing_ids (must exist in the input), summary_rationale ≤ 280 chars. Pre-market runs between 08:00 and 09:05 IST (not latency-critical, but must finish in time). During market hours, a new filing for a watched stock triggers one re-score (should finish within about 1–2 minutes).
Current default in the plan: Anthropic Claude via the official SDK. Published list prices to verify: Claude Haiku 5.5 $0.10 input / $0.50 output per million tokens; Claude Sonnet 5.5 $2 / $10; Claude Opus 5.5 $4 / $20; Batch API 50% off; prompt caching discounts.

# OUTPUT FORMAT (strict; about 3,000 words max; be decisive; no long introductions)
## 1. Key decisions (≤ 10 bullets)
## 2. Findings: one subsection per question (Q1, Q2, …), each with: answer, recommendation, alternatives considered, monthly cost (₹), pitfalls, source refs [n]
## 3. Decision rows (markdown table): | ID | Topic | Decision | Model/package==version or service | Monthly cost (₹) | Confidence H/M/L | Sources |   (use IDs 1D-01, 1D-02, …)
## 4. Snippets (only those requested below)
## 5. Open questions & UNVERIFIED items
## 6. Sources (numbered; URL; document date; PRIMARY or SECONDARY)

# YOUR CHUNK: 1D — LLM catalyst scoring under zero budget
Q1. Cost model: estimate tokens per stock per day (input chunks + instructions; output about 150 tokens) and monthly cost (22 trading days) for Claude Haiku 5.5, Sonnet 5.5 and Opus 5.5, with and without prompt caching and the Batch API. Verify current prices from Anthropic's pricing page. Is the Batch API's turnaround reliable enough for an 08:00–09:05 window? Are there free credits or free tiers?
Q2. Free alternatives, compared honestly on quality, reliability and privacy: (a) local open-weight models on CPU via llama.cpp / Ollama (e.g., Qwen3, Llama, Gemma, Phi, Mistral families; which sizes fit 16 GB RAM; tokens/sec on CPU; quality on financial text classification); (b) free hosted API tiers (Google Gemini API free tier, Groq, OpenRouter free models, Cerebras, GitHub Models, etc.): rate limits, data-training terms, stability.
Q3. How much can be done WITHOUT an LLM? Keyword/regex rules, zero-shot NLI models, FinBERT-style classifiers, small fine-tuned classifiers on CPU. What accuracy is realistic for Indian filing categories and direction? Propose a tiered design: rules → small classifier → LLM only for the ambiguous remainder, with the estimated share of filings reaching each tier.
Q4. Structured output reliability per option: JSON-schema / constrained decoding support (Anthropic structured outputs, llama.cpp grammars / GBNF, Ollama format=json schema, Gemini responseSchema), plus a validation and retry policy.
Q5. Prompt design for financial event classification: rubric, few-shot examples, confidence calibration, citing filing IDs only from the given input, refusing to invent facts, handling multi-filing conflicts. Include anti-hallucination checks the code can run (citation ID validation, rationale length, enum validity).
Q6. Evaluation on a zero budget: build a labelled set from historical NSE filings plus next-day open/close returns (free data sources); how many examples are needed; metrics (accuracy, macro-F1 by class, calibration, directional hit rate); how to compare the tiers and models in Q2–Q3 cheaply.
Q7. Intraday re-scoring on new filings: polling cadence for new announcements, end-to-end latency budget, de-duplication, and a daily LLM spend cap with automatic fallback to NEUTRAL.
Snippets requested: (a) a provider-agnostic Python interface (`ScoringBackend` protocol) with rule-based, local-model and Claude implementations (signatures only, ≤ 40 lines); (b) a compact system prompt + output JSON schema for the classifier.
===== END CHUNK 1D =====
```

---

## CHUNK 1E — Pipeline Engineering, Reliability & Testing

```text
===== BEGIN CHUNK 1E =====
# SHARED CONTEXT (read first)
Project: "TradeAssist", a personal-use, single-user, AI-assisted INTRADAY trading system for NSE India cash equities (about 200 F&O stocks). Solo developer.
ZERO-BUDGET RULE: the owner cannot spend money on this project. Prefer free, open-source, self-hosted options. For EVERY recommendation, state the monthly cost in ₹ (and USD) and the licence.
COMPLIANCE RULE (verified Nov 2026): NSE's website Terms of Use prohibit scraping or automated access to www.nseindia.com (incl. its /api/* JSON endpoints). Prefer broker APIs, NSE's official RSS feeds (nsearchives.nseindia.com/content/RSS/…) and NSE's published archive files at polite rates for personal use. Do NOT recommend bypassing bot protection (Akamai, TLS impersonation).
Date: late November 2026. Prefer 2025–2026 sources. Give library versions with release dates. If you cannot verify something, write "UNVERIFIED". Never invent versions or APIs.
Already-decided stack: Python 3.14, uv, asyncio (stdlib, no uvloop), pydantic v2, msgspec/orjson, polars 2.x, PostgreSQL 18 + pgvector 0.8 (SQLAlchemy 2.1 async + asyncpg, Alembic), Valkey 8.1 (redis-py 8 asyncio client), httpx for all HTTP (NSE website scraping is ruled out by its Terms of Use), structlog, prometheus-client, pytest + pytest-asyncio + hypothesis + syrupy snapshots + respx; an injectable Clock (real/simulated) and a custom Clock-driven async job scheduler; a fail-closed TRADING_HALTED flag.
Architecture laws: the LLM never does math; the LLM is never on the live trading path; every external step has a deterministic fallback; unknown state means "do not trade".
Phase 1 pipeline (08:00–09:12 IST, every trading day): (1) fetch NSE pre-open, corporate announcements (+ download PDFs), FII/DII, participant-wise OI, event-risk lists; (2) extract text, chunk, embed, index (Postgres/pgvector + BM25); (3) score about 20–80 stocks with rules + LLM into CatalystRegimeScorecards; (4) cache them in Valkey (key catalyst:{YYYYMMDD}:{symbol}) with a Postgres copy and a local JSON snapshot. Hard deadline: scorecards ready by 09:05; anything missing defaults to NEUTRAL. During market hours: poll for new filings every 2–5 minutes and re-score.

# OUTPUT FORMAT (strict; about 3,000 words max; be decisive; no long introductions)
## 1. Key decisions (≤ 10 bullets)
## 2. Findings: one subsection per question (Q1, Q2, …), each with: answer, recommendation, alternatives considered, monthly cost (₹), pitfalls, source refs [n]
## 3. Decision rows (markdown table): | ID | Topic | Decision | Package==version (release date) | Monthly cost (₹) | Confidence H/M/L | Sources |   (use IDs 1E-01, 1E-02, …)
## 4. Snippets (only those requested below)
## 5. Open questions & UNVERIFIED items
## 6. Sources (numbered; URL; document date; PRIMARY or SECONDARY)

# YOUR CHUNK: 1E — Pipeline engineering, reliability & testing
Q1. Orchestrating a deadline-bound pre-market DAG in plain asyncio (no Airflow/Prefect): TaskGroup, per-step timeouts and budgets, partial results, degrade-to-default, cancellation safety. Should a lightweight library be used (e.g., aiostream, anyio, or a small DAG runner), or plain stdlib? Show the recommended pattern.
Q2. Polite and resilient HTTP: rate limiting (aiolimiter or alternatives), retry with jitter (tenacity), circuit breakers (purgatory, aiobreaker, pybreaker or custom; check maintenance status in 2026), HTTP response caching (hishel or alternatives) — all with httpx.
Q3. Storage design: Postgres 18 tables for announcements, attachments (hash-based dedup), extracted text, chunks + embeddings, scorecards, and LLM call logs (tokens/cost); idempotency keys and upserts; retention; Valkey key design and TTL; a local JSON snapshot fallback; where PDFs are stored on a zero budget (local disk vs free object storage).
Q4. Testing without spending money: golden files recorded from real responses; schema-drift detection (strict pydantic models, nightly canary jobs); deterministic RAG tests; testing LLM components with record/replay and fake backends; property tests for the parsers; a full simulated morning run with the simulated clock.
Q5. Observability for a data pipeline: which metrics and data-quality checks to emit (freshness, row counts, extraction failure rate, LLM fallback rate, per-step durations), thresholds that should alert, and how to surface a "data incomplete → NEUTRAL" state clearly.
Q6. Concurrency limits on a small machine: how many parallel PDF downloads, extractions and embedding batches on a 4–8 core CPU with 8–24 GB RAM; process pools vs threads for CPU-bound extraction/embedding in an asyncio app on Python 3.14.
Snippets requested: (a) a pre-market DAG skeleton with deadlines and NEUTRAL fallback (≤ 50 lines); (b) the Postgres DDL for the Phase 1 tables (compact).
===== END CHUNK 1E =====
```

---

## CHUNK 1F — Zero-Cost Infrastructure & Broker Audit (cross-cutting)

```text
===== BEGIN CHUNK 1F =====
# SHARED CONTEXT (read first)
Project: "TradeAssist", a personal-use, single-user, AI-assisted INTRADAY trading system for NSE India cash equities. Solo developer in India.
ZERO-BUDGET RULE: the owner cannot spend money on this project. Find the cheapest workable setup, ideally ₹0/month. For EVERY option, state the monthly cost in ₹ (and USD), the free-tier limits, whether it is permanent ("always free") or a trial/credit, and the risks (account suspension, idle reclamation, card requirement).
COMPLIANCE RULE (verified Nov 2026): NSE's website Terms of Use prohibit scraping or automated access to www.nseindia.com (incl. its /api/* JSON endpoints). Prefer broker APIs, NSE's official RSS feeds (nsearchives.nseindia.com/content/RSS/…) and NSE's published archive files at polite rates for personal use. Do NOT recommend bypassing bot protection (Akamai, TLS impersonation).
Date: late November 2026. Prefer 2025–2026 sources. If you cannot verify something, write "UNVERIFIED". Never invent prices, limits or URLs.
Hard requirements from regulation and design:
  • SEBI's retail algo framework (in force since 1 Apr 2026) requires broker API order requests to come from a STATIC, broker-whitelisted public IPv4 address (changeable at most about once a week). Market-data calls do not need it.
  • Execution node: runs 08:00–16:00 IST on trading days; Python app + PostgreSQL 18 + Valkey; about 2 vCPU / 4–8 GB RAM is enough; must be reliable during market hours.
  • Research node: downloads NSE's public RSS/archive files and filing PDFs (NSE may block some cloud IPs), PDF extraction, CPU embeddings (about 2–4 GB RAM for the model), backtests; can be the developer's own computer.
  • Needs: daily backups, an immutable 5-year audit-log archive, alerting to Telegram, error tracking, CI for a GitHub repo.
Current plan (to be replaced if a free option works): AWS ap-south-1 t4g.large + Elastic IP (about $40/month), AWS SSM, S3 Object Lock, Grafana Cloud free, Sentry free, GitHub Actions.

# OUTPUT FORMAT (strict; about 3,000 words max; be decisive; no long introductions)
## 1. Key decisions (≤ 10 bullets)
## 2. Findings: one subsection per question (Q1, Q2, …), each with: answer, recommendation, alternatives considered, monthly cost (₹), limits, risks, source refs [n]
## 3. Decision rows (markdown table): | ID | Topic | Decision | Service/plan | Monthly cost (₹) | Confidence H/M/L | Sources |   (use IDs 1F-01, 1F-02, …)
## 4. Snippets (only those requested below)
## 5. Open questions & UNVERIFIED items
## 6. Sources (numbered; URL; document date; PRIMARY or SECONDARY)

# YOUR CHUNK: 1F — Zero-cost infrastructure & broker audit
Q1. Free cloud VMs in Indian regions (Mumbai/Hyderabad) in Nov 2026: Oracle Cloud Always Free (Ampere A1 limits, reserved public IPv4 free or not, idle-instance reclamation policy, capacity availability in India regions, card verification), AWS Free Tier (post-2025 credit-based model; Elastic IP charges), Google Cloud free tier (region restrictions, static IP charges), Azure free. Which gives a FREE, STABLE public IPv4 usable for broker whitelisting? Reliability for market hours?
Q2. Home alternative: running the execution node on a home computer. Cost of a static IP from Indian ISPs (Jio Fiber, Airtel Xstream, ACT, BSNL), power/internet reliability, UPS needs. Is there any compliant way to use a dynamic IP (no)? Compare with Q1.
Q3. Brokers ranked purely by cost for this use: which give a FREE order-placement API AND FREE real-time market data (WebSocket ticks with depth, historical intraday candles) in Nov 2026, and what brokerage per intraday order? Cover Upstox, Dhan (Data API fee?), FYERS, Angel One, Zerodha Kite Connect (fees), Kotak Neo, Shoonya/Finvasia, Flattrade, Alice Blue, 5paisa, Groww. Include static-IP registration process, any minimum activity or account fees, and SDK quality.
Q4. Free monitoring and alerting: Grafana Cloud free, Sentry free, healthchecks.io, UptimeRobot, Better Stack free; a Telegram bot (free). Limits and fit for a dead-man's switch.
Q5. Free backups and object storage, including IMMUTABILITY/object-lock on free tiers: Oracle Object Storage (Always Free 20 GB? retention rules), Cloudflare R2 (10 GB free; bucket locks?), Backblaze B2 (10 GB free; Object Lock?), others. Best free option for daily Postgres backups plus a 5-year append-only audit archive (estimated size: a few GB per year).
Q6. Free secrets management (if AWS SSM isn't used): OCI Vault free tier, sops + age, Bitwarden Secrets Manager free, Infisical free. Recommend one for a single VM.
Q7. Free CI and registry: GitHub Actions minutes for private vs public repos, GHCR limits; whether to keep the repo private.
Q8. Final recommendation: a ₹0 (or minimum-cost) deployment blueprint table (component | service | cost | limits | risk | fallback), and the list of costs that are truly unavoidable (if any) with the cheapest option for each.
Snippets requested: (a) the blueprint table from Q8; (b) a short step list to provision the recommended free execution VM with a reserved public IPv4.
===== END CHUNK 1F =====
```

---

## COMPILE PROMPT (run after 1A–1F are done)

```text
===== BEGIN COMPILE PROMPT =====
# ROLE
You are a technical editor and solution architect. Below this prompt I will paste SIX research reports (chunks 1A–1F) written by different agents for Phase 1 of "TradeAssist", a personal-use, zero-budget, AI-assisted NSE intraday trading system built by a solo developer in Python 3.14. Your job is to MERGE them into one consistent, implementation-ready Phase 1 research report. Do NOT do new research and do NOT add facts that are not in the reports, except to point out an obvious contradiction or error.

# RULES
1. Keep every decision, number, URL and version that a report supports. When reports disagree, prefer: PRIMARY sources over secondary → newer sources over older → the report with a source over one without. If it's still unclear, keep both and list the conflict.
2. ZERO-BUDGET CHECK: flag every item that costs money. The final cost table must show the total monthly cost and mark each paid item with its free alternative.
3. Preserve "UNVERIFIED" labels. Do not upgrade confidence.
4. Remove duplicates; keep the clearest wording.
5. Keep the chunk decision IDs (1A-01 …) in a "Source IDs" column so each final decision can be traced back.
6. Be concise: target about 5,000–6,000 words in total.

# OUTPUT FORMAT (strict)
## 1. Executive summary (≤ 15 bullets)
## 2. Final decision register: | ID (P1-01…) | Topic | Decision | Package==version / service | Monthly cost (₹) | Confidence | Source IDs |
## 3. Zero-budget cost table: | Component | Choice | Cost/month (₹) | Free alternative | What we lose if free | — with the TOTAL, and a list of truly unavoidable costs
## 4. Data-source catalogue: | Dataset | Source/URL | Method | Auth/cookies | Publish time IST | Format | Free? | Fallback |
## 5. Pre-market pipeline design: step list with IST times, deadlines, concurrency limits and the NEUTRAL fallback for each step
## 6. Filing classification & veto rules: the category→rule table, the hard-veto list, and the fii_participant_regime formula
## 7. Document processing & retrieval config: extractor, OCR rule, chunking, embedding model, sparse retrieval, fusion, reranker yes/no, pgvector settings
## 8. Scoring strategy: tiers (rules → classifier → LLM), chosen model(s) and cost, prompt + JSON schema, validation & retry, spend cap, evaluation plan
## 9. Storage & caching: tables (compact DDL), Valkey keys/TTLs, snapshot fallback, PDF storage
## 10. Testing & observability plan
## 11. Infrastructure & broker recommendation (from 1F): blueprint table and its impact on the overall project plan (hosting, broker, monitoring, backups)
## 12. Pinned dependency additions: package==version (release date) grouped as research-node / execution-node / dev
## 13. Conflicts found between reports and how they were resolved (or left open)
## 14. Open questions for the developer
## 15. Consolidated sources (deduplicated, numbered, with which chunk cited them)

Now wait for the six reports, which follow this prompt. If fewer than six are pasted, compile what you have and list the missing chunks at the top.
===== END COMPILE PROMPT =====
```

---

## ADDENDUM — CHUNK 1A-bis: compliant sources for website-only datasets (added 2026-11-28)

The compiled Phase 1 report relied on `www.nseindia.com/api/*` for six datasets, because chunks 1A and 1B ran before the compliance rule was added. This single, narrow prompt looks for compliant replacements. Run it in **one** agent chat; no compile step is needed. Save the answer as `docs/research-reports/phase-1/1A-bis.md`.

```text
===== BEGIN CHUNK 1A-bis =====
# CONTEXT
Personal-use, single-user NSE India intraday trading system (≈200 F&O stocks). Solo developer, ZERO BUDGET (₹0/month; state the ₹ cost of anything you suggest).
COMPLIANCE RULE (verified Nov 2026): NSE's website Terms of Use (sections 8, 13, 19) prohibit automated access to www.nseindia.com, including its /api/* JSON endpoints. Do NOT recommend scraping it, TLS impersonation, residential-IP tricks or any bot-protection bypass. Acceptable sources: (a) broker APIs used under the broker's terms (Upstox, Shoonya/Finvasia, Angel One SmartAPI, FYERS, Dhan, Zerodha); (b) NSE's published files and official RSS feeds on nsearchives.nseindia.com; (c) other official regulator/exchange publications with terms that allow personal automated use (quote the terms); (d) deriving the data ourselves from sources (a)–(c).
Date: late November 2026. Cite sources with dates. Write UNVERIFIED when you cannot confirm something. Never invent URLs, endpoints or fields.

# QUESTIONS (answer each with: best compliant source, exact URL/endpoint, fields, publish time IST, cost, licence/terms quote, reliability, and a fallback)
Q1. RESULTS / BOARD-MEETING CALENDAR (which F&O companies announce results or fund-raises TODAY): any broker API that exposes corporate events or results calendars? Any nsearchives file or RSS feed (e.g. a board-meetings feed)? If none, confirm the "derive it ourselves" approach: parse Regulation 29 prior-intimation filings from Online_announcements.xml (what wording/fields reliably give the meeting date and agenda; how many days in advance they're filed; failure modes).
Q2. FII/DII PROVISIONAL CASH-MARKET FLOWS (daily net buy/sell, ₹ crore): is there any nsearchives file, official RSS, NSDL/CDSL FPI publication (e.g. NSDL FPI daily trends), or broker API that provides this? NSDL's FPI data: URL, publish time, terms, and how it differs from NSE's provisional figures.
Q3. PRE-OPEN EQUILIBRIUM (IEP), final quantity, total buy/sell quantity for F&O stocks after the 09:10–09:12 matching: which of Upstox, Shoonya, Angel One, FYERS, Dhan expose these via REST quotes or WebSocket during 09:00–09:15 (field names, docs links)? Any nsearchives pre-open file?
Q4. CORPORATE ANNOUNCEMENTS CATCH-UP: how far back does Online_announcements.xml go (items/time window)? Is there an official nsearchives daily archive of announcements (file name pattern) to fill gaps after a weekend or PC downtime?
Q5. XBRL FINANCIAL RESULTS: are XBRL files for results reachable via links in the RSS feed or nsearchives paths (not the website API)? URL pattern if so.
Q6. BSE ALTERNATIVE: does BSE (bseindia.com) publish terms that permit or prohibit automated access to its announcement API (api.bseindia.com) and its RSS feeds? Quote them. Does BSE offer an official corporate-announcements RSS feed?

# OUTPUT FORMAT (≤ 2,000 words)
## 1. Summary table: | Dataset | Best compliant source | URL/endpoint | Publish time IST | Cost | Terms OK? (quote) | Confidence |
## 2. Findings per question (Q1–Q6)
## 3. Datasets with NO compliant source (say so plainly) and the recommended degraded behaviour
## 4. Sources (numbered; URL; date; PRIMARY/SECONDARY)
===== END CHUNK 1A-bis =====
```
