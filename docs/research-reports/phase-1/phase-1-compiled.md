# Phase 1 Compiled Research Report (chunks 1A–1F)

> **Provenance:** output of the COMPILE prompt in `docs/research-prompts/phase-1-ingestion-rag.md`, pasted into the Claude session on 2026-11-28 and saved here as received.
> ⚠️ **Important caveat:** chunks **1A and 1B were run with the ORIGINAL prompt wording**, before the 0B compliance update. This report therefore recommends scraping `www.nseindia.com/api/*` with `curl_cffi` TLS impersonation and using a residential IP to get past Akamai. NSE's Terms of Use forbid that (0B V32). How the plan handles this is in `docs/IMPLEMENTATION_PLAN.md` → Phase 1 and Appendix H (decision D15).
> **Formatting:** saved as received. Markdown link artefacts from the paste (`[url](url)`) are kept. Nothing was reworded.

---

## 1. Executive summary

* **Zero recurring infrastructure cost (₹0/month):** All Phase 1 data ingestion, document processing, retrieval, LLM scoring, storage, hosting, monitoring, backups, secrets, and CI run permanently at ₹0/month; only statutory taxes/exchange charges and per-order brokerage are unavoidable.
* **Split-node topology solves two constraints simultaneously:** Run the **Research Node** (NSE scraping, PDF extraction, CPU embeddings, backtests) on the developer's home PC (residential IP bypasses NSE's Akamai datacenter blocks), and run the **Execution Node** on Oracle Cloud Infrastructure (OCI) Always Free in Mumbai (`ap-mumbai-1`, `VM.Standard.A1.Flex`, 2 OCPU, 8–12 GB RAM, Reserved Public IPv4) on PAYG with a ₹1 budget alert to satisfy SEBI's April 1, 2026 static-IP algo mandate and prevent 7-day idle reclamation.
* **Custom async NSE client, no third-party wrappers:** Build a ~150-line async client on `curl_cffi==0.17.0` (`impersonate="chrome"`) with `aiolimiter==1.3.0`, `tenacity==9.2.1`, and `purgatory==3.0.2`. Warm cookies on a filings/pre-open subpage (not the stricter homepage), prefer `nsearchives.nseindia.com` CSV/RSS/PDFs, migrate off retired `/api/quote-equity` and `/api/equity-stockIndices` to `NextApi/GetQuoteApi`, and use BSE (`api.bseindia.com`) mapped by ISIN as a free announcement backup.
* **Two-stage pre-market schedule anchored to NSE's Sept 7, 2026 pre-open shift:** Complete heavy EOD archives, overnight filings, extraction, embedding, and LLM scoring by a hard **09:05 IST** deadline (Stage 1–3), then execute a deterministic, zero-LLM **Stage 4** pre-open merge at **09:10:45–09:11:30 IST** (after the post-Sept 7, 2026 random close window of 09:08–09:10 IST settles) before market open at 09:15 IST.
* **Deterministic rules always override the LLM:** Classify NSE filings via ordered regex on `desc` + `attchmntText` first (~50–60% resolved in under 5 ms), hard-veto toxic/binary risks (F&O ban, results today, auditor/CEO/CFO resignation, adverse SEBI/RBI/USFDA/NCLT orders, Short-Term ASM, ex-date actions, pre-open gap over ±6%, or stale core feeds) to `TOXIC_NO_TRADE` + `event_risk_veto=True`, and compute `fii_participant_regime` deterministically from FII Index Futures + Cash + Client divergence (excluding DII stock-future hedges and damping on monthly expiry/rollover).
* **Permissive-license CPU document & hybrid retrieval stack:** Parse NSE financials XBRL-first (`lxml`), triage/render PDFs with `pypdfium2==5.15.2`, extract text/tables with `pdfplumber==0.11.11` (`docling==2.154.0` fallback), and run selective CPU OCR (`rapidocr==3.10.0` primary, `tesseract==5.5.4` `eng+hin` fallback, capped at first 3 pages on DSC-exempt scans). Embed with quantized ONNX `BAAI/bge-base-en-v1.5` (768-dim, 0.21 GB via `fastembed==0.9.1`), fuse with PostgreSQL 18 native `tsvector` GIN (`simple || english`) via RRF ($k=60$), and rely on composite B-tree `(symbol, published_at DESC)` exact scans over `halfvec(768)` (`pgvector==0.8.7`).
* **Tiered zero-budget LLM scoring with strict guardrails:** Route ~55% of filings to Tier 0 rules, ~15–20% to Tier 1 CPU `ProsusAI/finbert` (ONNX, resolve at ≥ 0.85 confidence once calibrated), and only ~20–30% (~5–25 stocks/day) to Tier 2 LLM: **Groq Free Tier** (`qwen/qwen3.8-27b` or `openai/gpt-oss-120b`) primary → **Gemini API Free Tier** (`gemini-3.5-flash-lite`) secondary → local **Ollama** (`qwen3:4b` Q4_K_M, `/no_think`) offline fallback. Reject Anthropic Batch API (24-hour SLA), GitHub Models (retired July 30, 2026), and Cerebras (30-day trial).
* **Unified storage and fail-closed degradation:** Store all relational, vector, dedup, and audit logs in PostgreSQL 18 (`uuidv7()`), hot scorecards in Valkey 8.1 (`catalyst:{YYYYMMDD}:{symbol}`, 36h TTL), atomic `os.replace` JSON snapshots on local disk, and SHA-256-deduplicated PDFs on local SSD. Every timeout, validation failure (after 1 retry), or quota breach degrades explicitly to `NEUTRAL` (`DEGRADED_NEUTRAL`) while preserving Tier 0 vetoes.
* **Plain stdlib `asyncio` DAG on standard GIL Python 3.14:** Use `asyncio.TaskGroup`, Clock-driven timeouts, `Semaphore(4..6)` downloads, `ProcessPoolExecutor(max_workers=2..4, max_tasks_per_child=50)` for PDF extraction isolation, and 1 serialized embedding worker (`OMP_NUM_THREADS=2..4`). Stay on standard GIL Python 3.14 (not `3.14t`).
* **Zero-cost broker, observability, backups & CI:** Use **Upstox** (cleanest ₹0 API + WebSocket + historical data) or **Shoonya** (₹0 API + ₹5/order equity intraday brokerage). Monitor via `prometheus-client` + `structlog` → **Grafana Cloud Free**, **Sentry Free**, **Healthchecks.io Free**, and **Telegram Bot**. Archive 5-year WORM audit logs in **OCI Object Storage Always Free** (20 GB locked Retention Rule), daily encrypted `pg_dump` in **Cloudflare R2 Free** (10 GB), secrets in **`sops` + `age`**, and CI in a private **GitHub Free** repo.

---

## 2. Final decision register

| ID | Topic | Decision | Package==version / service | Monthly cost (₹) | Confidence | Source IDs |
| --- | --- | --- | --- | --- | --- | --- |
| P1-01 | HTTP/TLS transport | Custom ~150-line async client with Chrome TLS impersonation; warm cookies on filings/pre-open subpage | `curl_cffi==0.17.0` (2026-10-25) | ₹0 | H | 1A-01 |
| P1-02 | Third-party NSE wrappers | Reject as runtime dependencies; reference source code only for URL updates | Rejected: `nse==5.2.0`, `nsepython==2.101`, `jugaad-data==0.37.1`, `nselib==2.5.1` | ₹0 | H | 1A-02 |
| P1-03 | Execution & research split | Execution VM + static IP on OCI Mumbai (PAYG, Always Free shapes); scraping/PDFs/embeddings on home PC | OCI Always Free `VM.Standard.A1.Flex` (2 OCPU, 8–12 GB RAM, `ap-mumbai-1`) + Reserved IPv4; Local PC | ₹0 | H | 1A-03, 1F-01, 1F-02 |
| P1-04 | Primary & backup filings feeds | NSE RSS + `/api/corporate-announcements` + `nsearchives` PDFs primary; BSE JSON mapped by ISIN as backup | `nsearchives.nseindia.com/content/RSS/Online_announcements.xml`, `nseindia.com/api/corporate-announcements`, `api.bseindia.com/.../AnnSubCategoryGetData/w` | ₹0 | H (NSE) / M (BSE) | 1A-04, 1A-05 |
| P1-05 | EOD institutional, risk & quote APIs | Direct `nsearchives.nseindia.com` CSV/XLS for OI/ban/bulk/block; `event-calendar`, `corporates-pit`, `fiidiiTradeReact`; `NextApi/GetQuoteApi` & `option-chain-v3` (avoid retired routes) | `nsearchives.nseindia.com/content/{nsccl,fo,equities}/*`, `nseindia.com/api/{event-calendar,corporates-pit,fiidiiTradeReact,holiday-master,NextApi/apiClient/GetQuoteApi}` | ₹0 | H (core) / M (some CSV paths UNVERIFIED) | 1A-06, 1A-07, 1B-03 |
| P1-06 | Broker API & market data | Primary all-in-one ₹0 API + WebSocket + historical data (also IEP quote fallback); lowest-brokerage alt Shoonya | Upstox API (alt: Shoonya ₹5/order; fallbacks: Angel One SmartAPI, FYERS v3, Flattrade) | ₹0 (+ trade fees) | H (API) / M (pre-open IEP UNVERIFIED) | 1A-08, 1F-03 |
| P1-07 | Pre-market schedule & pre-open cutoff | Two-stage pipeline: heavy EOD + filings + LLM done by 09:05 IST; deterministic pre-open merge at 09:10:45–09:11:30 IST (post-Sept 7, 2026 random close); derive T-1 from holiday master | `nseindia.com/api/market-data-pre-open?key=FO`, `nseindia.com/api/holiday-master?type=trading` | ₹0 | H | 1A-09, 1B-05 |
| P1-08 | Announcement routing & hard vetoes | Two-tier ordered regex on `desc` + `attchmntText`; hard-veto binary/governance shocks deterministically (always overrides LLM); bias only on post-release earnings, orders, ratings | Python stdlib `re` + deterministic rule engine | ₹0 | H (routing) / M (intraday decay UNVERIFIED) | 1B-01, 1B-02 |
| P1-09 | FII/DII & Participant OI regime | Deterministic 4-factor score (FII Idx Fut Long %, 5d net delta, 3d cash, FII-Client spread), exclude DII stock futures, halve score on expiry/rollover | `fiidiiTradeReact` + `fao_participant_oi_{ddMMyyyy}.csv` | ₹0 | M (next-day alpha UNVERIFIED) | 1B-04 |
| P1-10 | Unified scorecard schema | Combine 6-class `catalyst_direction`, `fii_participant_regime`, `event_risk_veto`, `veto_reasons`, `filing_category`, pre-open metrics, `data_freshness_ok`, `status` (`OK`/`DEGRADED_*`), `completeness`, `missing_inputs` | `pydantic>=2.9` (exact Nov 2026 pin UNVERIFIED) | ₹0 | H | 1B-06 |
| P1-11 | Document extraction (XBRL + PDF) | XBRL-first for Integrated Filing – Financial; `pypdfium2` triage/300 DPI render + `pdfplumber` text/tables primary; `docling` complex-layout fallback; skip AGPL `PyMuPDF` | `lxml` (ver UNVERIFIED), `pypdfium2==5.15.2` (Nov 2026), `pdfplumber==0.11.11` (2026-11-20), `docling==2.154.0` (2026-11-26) | ₹0 | H (primary) / M (fallback) | 1B-07, 1C-01, 1C-02, 1C-03 |
| P1-12 | Selective CPU OCR | ONNX CPU OCR primary for English/numerals; `tesseract` (`eng+hin`) fallback for Hindi; trigger on under 50 non-ws chars, over 20% garbage/CID, or over 70% image area with under 100 chars; cap at first 3 pages on DSC-exempt scans | `rapidocr==3.10.0` (2026-10-08), `tesseract==5.5.4` (2026-10-28) | ₹0 | H (3.14 wheel for rapidocr UNVERIFIED) | 1B-07, 1C-04, 1C-05 |
| P1-13 | CPU embeddings | Quantized int8 ONNX `BAAI/bge-base-en-v1.5` (768-dim, 0.21 GB; drop to `bge-small-en-v1.5` 384-dim on tight 8 GB RAM) | `fastembed==0.9.1` (2026-10-24) | ₹0 | H | 1C-06 |
| P1-14 | Sparse retrieval, fusion & reranking | Postgres 18 `tsvector('simple') || tsvector('english')` + GIN + `ts_rank_cd`; RRF ($k=60$); skip reranker when filtered candidates ≤ 25, else `Xenova/ms-marco-MiniLM-L-6-v2`; optional `bm25s` offline rescore | PostgreSQL 18, `fastembed==0.9.1`, optional `bm25s==0.3.16` (2026-10-28) | ₹0 | H | 1C-07, 1C-08 |
| P1-15 | Vector & relational storage | Postgres 18 (`uuidv7()`, 6 core tables) + `pgvector` `halfvec(768)` + composite B-tree `(symbol, published_at DESC)` (skip HNSW until unfiltered historical search); Valkey 8.1 (36h TTL) + atomic JSON snapshot + local SSD PDFs | PostgreSQL 18, `pgvector==0.8.7` (2026-10-01), Valkey 8.1, local SSD | ₹0 | H | 1C-09, 1E-06, 1E-07 |
| P1-16 | Tiered scoring funnel & LLMs | Tier 0 rules (~55%) → Tier 1 CPU `ProsusAI/finbert` ONNX (≥ 0.85 conf, ~15–20%) → Tier 2 LLM (~20–30%): Groq Free primary → Gemini Free secondary → Ollama `qwen3:4b` Q4_K_M offline; defer Claude Haiku 5.5 + 5m cache (₹45/mo unfiltered) | `onnxruntime`, `ProsusAI/finbert`, `groq` (`qwen/qwen3.8-27b` / `openai/gpt-oss-120b`), `google-genai` (`gemini-3.5-flash-lite`), `ollama` (`qwen3:4b`) | ₹0 (₹45 if Claude Haiku 5.5 paid) | H (Groq/rules) / M (Gemini/Ollama) | 1D-01, 1D-02, 1D-03, 1D-04, 1D-05 |
| P1-17 | Structured output, validation & polling | Native JSON Schema decoding + flat 5-field Pydantic validation + citation/veto/number guardrails + max 1 retry → `NEUTRAL`; intraday 60–90s polling with SHA-256 Postgres dedup + hard daily cap | `pydantic>=2.9`, provider native schema, PostgreSQL 18 | ₹0 | H | 1D-06, 1D-08 |
| P1-18 | Evaluation suites (retrieval + scoring) | 100-query hand-verified NSE retrieval gold set (`Recall@5/10`, `MRR@10`) + 250–300 audited filing classification gold set with `yfinance`/Bhavcopy excess returns (`Macro-F1`, veto recall ≥ 95%, ECE) | `ranx==0.3.21` (2025-08-07; fallback `ir-measures==0.4.3`), `yfinance`, `scikit-learn` | ₹0 | H (`ranx` 3.14 wheel UNVERIFIED) | 1C-10, 1D-07 |
| P1-19 | Pre-market DAG & concurrency | Plain stdlib `asyncio` (`TaskGroup` + Clock-driven timeouts + partial-result `safe_call`) on standard GIL Python 3.14; `Semaphore(4..6)` net, `ProcessPoolExecutor(2..4)` PDF, 1 embed worker | Python 3.14 stdlib (`asyncio`, `concurrent.futures`) | ₹0 | H | 1E-01, 1E-10 |
| P1-20 | HTTP politeness, retries, breaker & cache | Layer order: Circuit Breaker → Rate Limiter → Retry with Jitter; `hishel` for `httpx`, 40-line Valkey/SQLite ETag cache for `curl_cffi` | `purgatory==3.0.2` (2026-11-11), `aiolimiter==1.3.0` (2026-09-07), `tenacity==9.2.1` (2026-10-07), `hishel==2.0.0` (2026-11-05) | ₹0 | H | 1E-02, 1E-03, 1E-04, 1E-05 |
| P1-21 | Zero-cost testing | Golden NSE JSON/PDF fixtures, 22:00 IST Pydantic drift canary, `respx` (`httpx`) + `FakeCurlSession` + `ScoringBackend` JSONL cassette replay, Hypothesis fuzzing, 4-scenario Clock replay | `pytest`, `hypothesis`, `syrupy`, `respx==0.23.0` (2026-04-07) | ₹0 | H | 1E-08 |
| P1-22 | Observability & alerting | 8 core Prometheus metrics + `structlog` JSON shipped to Grafana Cloud Free + Sentry Free + Healthchecks.io dead-man's switch + Telegram Bot | `prometheus-client` (patch UNVERIFIED), `structlog`, Grafana Cloud Free, Sentry Developer Free, Healthchecks.io Free, Telegram Bot | ₹0 | H (services) / M (thresholds UNVERIFIED) | 1E-09, 1F-04, 1F-05 |
| P1-23 | Backups, WORM audit, secrets & CI | 5-year WORM audit archive in OCI Object Storage (locked Retention Rule); daily encrypted `pg_dump` in Cloudflare R2; Git-encrypted secrets via `sops` + `age`; private GitHub Actions CI + SSH/Compose deploy | OCI Object Storage Always Free (20 GB), Cloudflare R2 Free (10 GB), `sops` + `age`, GitHub Free (2,000 Linux min/mo) | ₹0 | H | 1F-06, 1F-07, 1F-08, 1F-09 |

---

## 3. Zero-budget cost table

*Exchange rate verified Nov 28, 2026: **1 USD = ₹93.00** (Chunk 1D). Every item below that carries a fee in alternative/rejected designs is flagged alongside its adopted ₹0 choice.*

| Component | Choice | Cost/month (₹) | Free alternative | What we lose if free |
| --- | --- | --- | --- | --- |
| **Execution VM + Static IPv4** | OCI Always Free `VM.Standard.A1.Flex` (2 OCPU, 8–12 GB RAM, `ap-mumbai-1`, PAYG) + Reserved IPv4 *(replaces PAID AWS `t4g.large` + EIP ~₹3,400/mo; AWS EIP alone $3.65/mo ≈ ₹310–₹339/mo; ISP static IP ₹100–₹600/mo; static-IP proxy ₹200–₹250+GST/mo)* | ₹0 | Adopted (OCI Always Free) | No paid SLA; Mumbai A1 capacity friction; strict international card verification; 7-day idle reclamation if PAYG upgrade is skipped |
| **Research Node (NSE scraping, PDFs, CPU embeddings)** | Developer's own home PC (residential IP) *(replaces PAID cloud VM + residential proxy)* | ₹0 | Adopted (Local PC) | Depends on local power/disk and PC uptime (non-critical if pre-market/off-hours; affects optional intraday NSE polling if PC sleeps) |
| **Market Data & Order Broker API** | Upstox API or Shoonya API *(replaces PAID Zerodha Kite Connect ₹500/mo, Dhan Data API ₹499+GST/mo, Groww API ₹499+GST/mo, FYERS Prime ₹499+GST/mo)* | ₹0 | Adopted (Upstox / Shoonya / Angel One / FYERS Std / Flattrade) | Shoonya/Flattrade have less polished SDKs and occasional RMS quirks vs. Zerodha; 9–10 req/s retail order cap; daily 2FA re-login |
| **NSE/BSE Filings, OI, Ban, Surveillance, Pre-Open** | Direct `nsearchives.nseindia.com` + `nseindia.com/api/*` + BSE backup *(replaces PAID StockEdge/Stolo/Trendlyne ₹199–₹1,500+/mo; Apify $0.05/rec; DataDaemon $0.003/row; NSE Data & Analytics)* | ₹0 | Adopted (Public exchange feeds + local Postgres history) | Must handle Akamai TLS/cookies, schema drift, and build local historical pre-open/OI tables; no commercial SLA or pre-built trend UIs |
| **PDF Extraction & OCR** | `lxml` (XBRL) + `pypdfium2` + `pdfplumber` + `docling` + `rapidocr` + `tesseract` *(replaces PAID AWS Textract / Google Document AI / commercial PyMuPDF license)* | ₹0 | Adopted (Local open-source CPU stack) | Slower CPU throughput on large/complex tables (`pdfplumber` / `docling`) vs. GPU/cloud OCR; must enforce 15 MB & 3-page OCR caps |
| **Embeddings, Vector DB & Cache** | `fastembed` (`bge-base-en-v1.5` int8 ONNX) + Postgres 18 (`pgvector==0.8.7`) + Valkey 8.1 | ₹0 | Adopted (Self-hosted open-source) | ~1.0 MTEB point lower than `bge-large-en-v1.5` (negligible at 10–60 filtered chunks); local RAM management |
| **Tier 2 LLM Scoring** | Groq Free Tier → Gemini API Free Tier → Local Ollama `qwen3:4b` *(replaces PAID Claude Haiku 5.5 + 5m cache at ₹45/mo unfiltered or ₹14/mo after Tier 0+1; Sonnet 5.5 ₹888/mo; Opus 5.5 ₹1,775/mo)* | ₹0 | Adopted (Groq Free + Gemini Free + Ollama CPU) | Rate-limited (Groq 8K TPM pacing, quarterly model deprecation); Gemini unpaid tier logs/trains on prompts (acceptable for public filings); slower/weaker 4B offline fallback; no Anthropic SLA |
| **Monitoring, Errors & Dead-Man's Switch** | Telegram Bot + Healthchecks.io Free (20 checks) + Sentry Developer Free (5k errors/mo) + Grafana Cloud Free (10k series, 50 GB logs) *(replaces PAID UptimeRobot Solo $12/mo)* | ₹0 | Adopted (4-tool free stack) | 14-day Grafana retention; Sentry email-only alerts & 5k/mo hard cap; Healthchecks 20-check cap |
| **5-Year WORM Audit & Daily DB Backups** | OCI Object Storage Always Free (20 GB, locked Retention Rule) + Cloudflare R2 Free (10 GB) + Local SSD PDFs *(replaces PAID S3/B2/R2 overage tiers)* | ₹0 | Adopted (OCI WORM + R2 Free / Backblaze B2 10 GB Free) | Strict cap discipline required: OCI Free-only deletes objects if > 20 GB post-trial (stay < 10 GB/tier on PAYG); R2 bills $0.015/GB-mo automatically above 10 GB |
| **Secrets & CI/CD** | `sops` + `age` + Private GitHub Actions Free (2,000 Linux min/mo) + SSH/Compose deploy | ₹0 | Adopted (`sops`+`age` + GitHub Free; alt: OCI Vault 150 free secrets, self-hosted runner) | Manual key backup for `age`; 2,000 CI min/mo and 500 MB package cap; avoid private GHCR images |
| **TOTAL RECURRING INFRASTRUCTURE & SAAS COST** | **Full Phase 1–Live Stack** | **₹0 / month** | — | — |

**Truly unavoidable costs (not infrastructure):**

1. **Statutory taxes & exchange fees:** STT, NSE transaction charges, SEBI turnover fee, stamp duty, and 18% GST — identical across all Indian brokers.
2. **Per-order brokerage (when trading live):** ₹5 + GST/order on equity intraday at Shoonya (Flattrade equity intraday brokerage UNVERIFIED; F&O is ₹0); ₹20/order or 0.05% at Upstox (₹10/order promo expiry conflicting: Sep vs. Dec 31, 2026). Standard Demat AMC may apply unless BSDA-eligible.
3. **Refundable international card verification holds:** One-time temporary ₹1–₹100 / $1–$100 authorization holds for OCI and Cloudflare R2 (not recurring).
4. **Contingency static IP (only if OCI signup fails):** BSNL Bharat Fiber static IP (₹100–₹200/mo) or SEBI-compliant static-IP proxy (₹200–₹250/mo + GST), plus one-time router mini-UPS (₹1,500) or desktop UPS (₹3,000–₹6,000+).

---

## 4. Data-source catalogue

| Dataset | Source / URL | Method | Auth / Cookies | Publish Time (IST) | Format | Free? | Fallback |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Pre-Open F&O Snapshot** *(schema fields UNVERIFIED live Nov 2026)* | `https://www.nseindia.com/api/market-data-pre-open?key=FO` | GET | `curl_cffi` Chrome TLS + subpage cookies (`nsit`, `nseappid`, `_abck`) | 09:00–09:10 (random close 09:08–09:10; final match ≤ 09:12; poll 09:10:45 & 09:11:30) | JSON | Yes | Free broker API (Upstox/Shoonya/FYERS/Angel One — pre-09:08 IEP exposure UNVERIFIED); else `NEUTRAL` |
| **Corporate Announcements (NSE JSON)** | `https://www.nseindia.com/api/corporate-announcements?index=equities&from_date=DD-MM-YYYY&to_date=DD-MM-YYYY` | GET | `curl_cffi` Chrome TLS + browser UA (+ subpage cookies fallback) | 24×7 real-time (IST timestamps, no offset) | JSON | Yes | NSE RSS XML → BSE JSON API |
| **Corporate Announcements (NSE RSS)** | `https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml` *(plus 22 other official RSS feeds)* | GET | Browser UA only (no cookies) | 24×7 rolling window | XML | Yes | NSE JSON date-range call (needed at 08:00 if PC was off overnight) → BSE JSON |
| **Corporate Announcements (BSE Backup)** | `https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w` *(PDFs: `bseindia.com/xml-data/corpfiling/AttachLive/<file>.pdf` or `AttachHis/`)* | GET | `curl_cffi` + UA + `Referer: https://www.bseindia.com/` + `Origin` | 24×7 real-time (anecdotally faster than NSE; exact delta UNVERIFIED) | JSON / PDF | Yes | NSE primary; map via static ISIN ↔ `NSE_SYMBOL` ↔ `BSE_SCRIP_CD` table |
| **NSE XBRL Filings** | `https://www.nseindia.com/api/xbrl/<id>` *(mandated same-day for Integrated Filing – Financial since Apr 1, 2025; Reg 29/30 within 24h)* | GET | `curl_cffi` Chrome TLS + cookies | Same day (financials) / ≤ 24h (Reg 29/30) | XML (XBRL) | Yes | `attchmntText` + first 3–4 pages of NSE PDF attachment (`nsearchives.nseindia.com/corporate/*.pdf`) |
| **Event / Board & Results Calendar** | `https://www.nseindia.com/api/event-calendar?index=equities&from_date=DD-MM-YYYY&to_date=DD-MM-YYYY` | GET | `curl_cffi` Chrome TLS + subpage cookies | Continuous (forward-looking for T+) | JSON | Yes | BSE `DefaultData/w`; if stale/unavailable → fail-safe `data_freshness_ok=False` |
| **Trading Holiday Master** | `https://www.nseindia.com/api/holiday-master?type=trading` | GET | `curl_cffi` Chrome TLS + subpage cookies | Annual / ad-hoc | JSON | Yes | Cached local holiday JSON in Postgres/repo |
| **Insider Trading / PIT (Reg 7)** | `https://www.nseindia.com/api/corporates-pit?index=equities&from_date=DD-MM-YYYY&to_date=DD-MM-YYYY&csv=true` | GET | `curl_cffi` Chrome TLS + subpage cookies | Daily as disclosures arrive | CSV / JSON | Yes | Omit non-critical PIT signal (`missing_inputs`) |
| **FII/DII Provisional Cash** *(exact schema UNVERIFIED live Nov 2026)* | `https://www.nseindia.com/api/fiidiiTradeReact` | GET | `curl_cffi` Chrome TLS + subpage cookies | ~18:30–20:00 (T-1) | JSON | Yes | Set `fii_participant_regime="NEUTRAL"` (`INSUFFICIENT_HISTORY`) |
| **Participant-wise OI** | `https://nsearchives.nseindia.com/content/nsccl/fao_participant_oi_DDMMYYYY.csv` *(migrated from `archives.nseindia.com`)* | GET | Browser UA only (no cookies) | ~18:00–19:30 (T-1) | CSV | Yes | Cache at 20:30 T-1; if missing → `NEUTRAL` regime |
| **FII Derivatives Stats** | `https://nsearchives.nseindia.com/content/fo/fii_stats_DD-Mon-YYYY.xls` | GET | Browser UA only (no cookies) | ~18:00–19:30 (T-1) | XLS | Yes | Derive primary regime from `fao_participant_oi` |
| **F&O Ban List (MWPL ≥ 95%)** | `https://nsearchives.nseindia.com/content/fo/fo_secban.csv` *(dated: `fo_secban_DDMMYYYY.csv`)* | GET | Browser UA only (no cookies) | ~18:00–20:00 (effective for T; verify header date) | CSV | Yes | Fail-safe: `data_freshness_ok=False` → halt/veto |
| **Bulk & Block Deals** | `https://nsearchives.nseindia.com/content/equities/bulk.csv` & `block.csv` | GET | Browser UA only (no cookies) | ~18:30–20:00 (T-1) | CSV | Yes | Mark `missing_inputs` (non-veto) |
| **Surveillance (Short-Term ASM / GSM / ESM) & Price Bands / Corp Actions** | `List_of_securities_shortlisted_under_ASM.csv`, `esm-latest.csv`, `sec_list.csv`, `corporates-corporateActions` *(exact 2026 direct CSV/API URLs UNVERIFIED; check `nseindia.com/all-reports` & `REG_IND_Annexure.pdf`)* | GET | Browser UA / cookies | EOD (effective for T) | CSV / JSON | Yes | BSE `DefaultData/w` for corp actions; Short-Term ASM + `fo_secban` are primary F&O vetoes (LT-ASM/ESM exclude F&O) |
| **Ad-hoc Quote / Derivatives / Option Chain** | `https://www.nseindia.com/api/NextApi/apiClient/GetQuoteApi?functionName={getSymbolData\|getSymbolDerivativesData\|getOptionChainData}&...` and `/api/option-chain-v3?type=Equity&symbol={SYM}&expiry=DD-Mon-YYYY` *(replaces retired `/api/quote-equity`, `/api/equity-stockIndices`)* | GET | `curl_cffi` Chrome TLS + subpage cookies | Real-time market hrs | JSON | Yes | Free broker REST/WebSocket (Upstox / Shoonya) |
| **Historical OHLC (Eval & Backtest Only)** | `yfinance` (`.NS` tickers) + NSE daily Bhavcopy CSVs | GET | None / Browser UA | EOD | CSV / DataFrame | Yes | Cross-check via NSE index archives |

---

## 5. Pre-market pipeline design

**Runtime & Concurrency Architecture (4–8 cores, 8–24 GB RAM, standard GIL Python 3.14):**

* **Orchestrator:** ~150-line stdlib `asyncio` `StageRunner` using `asyncio.TaskGroup`, Clock-driven timeouts (`deadline - clock.now()`), and per-task `safe_call()` wrappers (re-raising `asyncio.CancelledError`, catching domain/network errors into `Result[T, Err]`). Stay on **standard GIL `python3.14`** (do not use opt-in `3.14t` or `InterpreterPoolExecutor` due to C-extension wheel/subinterpreter safety).
* **HTTP Client Layering:** `purgatory==3.0.2` circuit breaker (per-origin: `nse_web`, `nse_pdf`, `llm_api`) → `aiolimiter==1.3.0` (`AsyncLimiter(2, 1.0)` for NSE JSON, `AsyncLimiter(1, 1.0)` for NSE PDFs, plus 300–2,500 ms randomized jitter) → `tenacity==9.2.1` (`wait_exponential_jitter(initial=1, max=30, jitter=2)`, `stop_after_attempt(4)`, retry only 429/5xx/transient errors). On HTTP 401/403, refresh subpage cookies under a single-flight `asyncio.Lock` with a 60 s backoff on repeat 403 before tripping the breaker.
* **Concurrency Caps:**
  * Network PDF downloads: `asyncio.Semaphore(4)` (4 cores) to `Semaphore(6)` (8 cores).
  * CPU PDF/OCR extraction: `ProcessPoolExecutor(max_workers=2)` (4 cores) to `max_workers=4` (8 cores), `max_tasks_per_child=50` (isolates C-library segfaults and memory leaks).
  * Local embeddings (`fastembed`): **1 dedicated persistent worker** (or `asyncio.to_thread` since ONNX Runtime releases GIL), batch size 16 (8 GB RAM) or 32 (16–24 GB RAM), `OMP_NUM_THREADS=2` (4 cores) or `4` (8 cores).
  * Tier 2 LLM calls: `asyncio.Semaphore(3..5)` further paced by Groq's 8K TPM org limit (~1 uncached 4,700-token call per 35–40 s; cached prompt tokens are excluded from Groq limits).

**Two-Stage Pre-Market Schedule + Intraday Delta (IST):**

1. **Optional T-1 Evening Pre-Cache (20:30 IST on T-1):**
   * *Tasks:* Download T-1 EOD archives (`fao_participant_oi_DDMMYYYY.csv`, `fii_stats_DD-Mon-YYYY.xls`, `fo_secban.csv`, `bulk.csv`, `block.csv`, `fiidiiTradeReact`) into Postgres 18 keyed by `trade_date` (derived via `/api/holiday-master?type=trading`, handling Mondays/post-holidays).
   * *Fallback:* Re-attempted at 08:00 IST.

2. **Stage 1 — Ingestion & Triage (08:00–08:15 IST; soft budget 600 s, hard cap 08:15 IST):**
   * *Tasks:* Warm `curl_cffi.AsyncSession` on `/companies-listing/corporate-filings-announcements`. Verify/fetch T-1 EOD archives (`as_of_date = T-1`), today's `fo_secban.csv` (check header date == T), surveillance lists, `/api/event-calendar`, `/api/corporates-pit`, and overnight corporate announcements (T-1 15:30 IST → T 08:10 IST) from NSE JSON + RSS, falling back to BSE JSON mapped via ISIN. Run Tier 0 regex triage to discard ~70%+ routine filings *before* PDF downloads.
   * *Concurrency:* 1–2 req/s JSON; `Semaphore(4..6)` + `aiolimiter(1, 1.0)` for priority PDF/XBRL downloads (skip PDFs > 15 MB unless high-priority catalyst; SHA-256 dedup).
   * *Fallback:* If `fo_secban.csv` or `event-calendar` fails/is stale → set `data_freshness_ok=False` (fail-safe: `event_risk_veto=True` or halt). If `fiidiiTradeReact` / `fao_participant_oi` fails → `fii_participant_regime="NEUTRAL"`. If NSE announcements fail → switch to BSE; if both fail → mark `missing_inputs=["announcements"]`, continue with `NEUTRAL` catalysts.

3. **Stage 2 — Extraction, OCR, Chunking & Indexing (08:15–08:35 IST; soft budget 900 s, hard cap 08:40 IST):**
   * *Tasks:* Parse XBRL first for financial results; run `pypdfium2` triage → `pdfplumber` text/table extraction → selective `rapidocr`/`tesseract` (max 3 pages on DSC-exempt scans) → `docling` fallback for broken multi-column layouts. Apply section/table-aware chunking, generate 768-dim `halfvec` embeddings via single `fastembed` worker, and upsert into Postgres 18 (`announcements`, `attachments`, `extracted_texts`, `document_chunks`).
   * *Concurrency:* `ProcessPoolExecutor(2..4)` extraction; 1 embedding worker (batch 16–32).
   * *Fallback:* Corrupt PDF (`BrokenProcessPool`) or per-file timeout marks `extracted_texts.status='FAILED'` and scores that symbol via `desc`/`attchmntText` Tier 0 rules (preserving subject-line vetoes) or `DEGRADED_NEUTRAL`.

4. **Stage 3 — Tiered Base Scoring & Hard Cutoff (08:35–09:05 IST; HARD DEADLINE 09:05:00 IST):**
   * *Tasks:* Compute deterministic `fii_participant_regime` and Tier 0 rules for all ~200 F&O stocks. Run Tier 1 local ONNX `ProsusAI/finbert` (auto-resolve ≥ 0.85 confidence with no Tier 0 conflict). Retrieve top-8 hybrid RRF chunks (36h window) and call Tier 2 LLM (Groq → Gemini → Ollama `qwen3:4b`) for the ambiguous ~10–25 stocks. Poll `Online_announcements.xml` / `/api/corporate-announcements` once at **08:55 IST** for late-morning filings. Flush base `CatalystRegimeScorecard`s to Postgres 18, Valkey 8.1, and atomic JSON snapshot (`≤ 3 s` shielded flush).
   * *Concurrency:* `Semaphore(3..5)` LLM calls within provider TPM/RPM caps.
   * *Fallback:* At **09:05:00 IST**, outer `asyncio.timeout` cancels remaining LLM tasks, emits `DEGRADED_NEUTRAL` (`missing_inputs=["deadline_timeout"]`, preserving all Tier 0 vetoes) for any unscored symbol, and flushes within 3 s. If > 25% of universe is degraded or core risk feeds failed, `_meta.overall_health = "HALT"` (`TRADING_HALTED=1`).

5. **Stage 4 — Deterministic Pre-Open Merge (09:10:45–09:11:30 IST; HARD DEADLINE 09:12:00 IST, ZERO LLM):**
   * *Tasks:* Because NSE's Sept 7, 2026 rules moved random closure to **09:08–09:10 IST** (limit-only lock 09:05–09:10; matching ends ≤ 09:12), fetch `/api/market-data-pre-open?key=FO` at **09:10:45 IST** (retry **09:11:30 IST**). Compute `preopen_gap_pct = pChange` and `preopen_imbalance_ratio = (totalBuyQuantity - totalSellQuantity) / (totalBuyQuantity + totalSellQuantity)`. Apply gap/liquidity vetoes (`|gap_pct| > 6.0%` or `finalQuantity == 0`), deterministically merge into cached scorecards, log daily snapshot to Postgres (NSE provides no pre-open archive), and atomically update Valkey + JSON snapshot by **09:12:00 IST** (3 min before 09:15 open).
   * *Selection Sweet Spot (non-veto):* Favor `0.75% ≤ |gap_pct| ≤ 4.0%`, `|imbalance_ratio| ≥ 0.30` aligned with gap direction, and `finalQuantity ≥ 10,000` shares or ≥ ₹1 Cr turnover at IEP.
   * *Fallback:* Free broker quote API (Upstox/Shoonya/FYERS/Angel One — pre-open IEP exposure UNVERIFIED); if unavailable by 09:12:00 IST, retain 09:05 base scorecards with `preopen_gap_pct=null` and `missing_inputs+=["preopen"]` (or `TRADING_HALTED` if pre-open is mandatory for live entries).

6. **Stage 5 — Intraday Re-Scoring Loop (09:15–15:30 IST, Research PC → OCI Valkey):**
   * *Tasks:* Poll NSE corporate announcements every **60–90 s** (never under 15 s) with SHA-256 dedup on `(symbol, filing_id)`, normalized text, and sorted active filing IDs. Target end-to-end latency ≤ 90 s (max 120 s: avg 30 s poll + 2–5 s extract + under 0.5 s Tier 0/1 + 2–6 s cloud LLM or 25–60 s local Ollama).
   * *Fallback:* If cloud quotas hit daily caps (80% soft cap) or HTTP 429 → failover to local Ollama (`timeout=90 s`) → emit `DEGRADED_NEUTRAL` while preserving Tier 0 `event_risk_veto`.

---

## 6. Filing classification & veto rules

### Category → Rule Table (Tier 0 Ordered Regex on `desc` + `attchmntText`)

*Match Tier 1 hard-veto patterns across both `desc`/`attchmntText` and extracted text (so disguised bad news inside an "Investor Meet" PDF cannot bypass vetoes), then Tier 2 directional catalysts, then Tier 3 routine filters.*

| NSE `desc` / `attchmntText` Regex Pattern (case-insensitive) | TradeAssist Category | Action (`VETO` / `BIAS` / `IGNORE`) | Notes / Override |
| --- | --- | --- | --- |
| `outcome of board meeting.*financial result\|integrated filing.*financial\|financial result` | Earnings/Results | `BIAS` (post-release) / `VETO` (if due today via calendar) | Parse XBRL first; if due today, hard veto. |
| `order\|contract\|letter of award\|\bloa\b\|work order\|bagged\|empanelment` | Order Win/Contract | `BIAS` (LLM verifies value vs. SEBI 2:2:5 threshold) | Discount confidence if `proposed`, `in-principle`, `MoU`, or `subject to`. |
| `\b(sebi\|rbi\|usfda\|cci\|irdai\|ed\|cbi\|income tax\|gst)\b.*(order\|penalty\|search\|raid\|warning\|483\|import alert\|ban\|show cause)` | Regulatory Action | `VETO` (adverse/ambiguous) / `BIAS` (explicit clearance/EIR) | Adverse regulatory action always overrides LLM. |
| `pledge\|encumbrance\|invocation of pledge\|sast.*28\(3\)` | Promoter Pledge/Encumbrance | `VETO` (invocation or pledge ≥ 50%) / `BIAS` (release) | Pledge invocation = forced selling risk. |
| `board meeting intimation\|prior intimation.*reg.*29` | Board Meeting Intimation | `IGNORE` (unless date == today & agenda == results/fundraise → `VETO`) | Routine intimations are noise. |
| `bulk deal\|block deal` | Block/Bulk Deal | `BIAS` (≥ 1% equity by known institution) / `IGNORE` (small/intra-group) | Confirm deal price vs. previous close. |
| `resignation.*(auditor\|cfo\|ceo\|managing director\|md\|independent director)\|cessation.*(auditor\|kmp)` | Auditor/KMP Resignation | `VETO` | Mandatory Reg 30 Item 7A/7B hard veto. |
| `credit rating\|crisil\|icra\|care ratings\|india ratings\|fitch\|moody` | Credit Rating Change | `BIAS` (upgrade/downgrade/watch) / `IGNORE` (reaffirmed) | Downgrade to default (`D` grade) / sub-investment = `VETO`. |
| `acquisition\|merger\|amalgamation\|demerger\|open offer\|qip\|preferential\|rights issue\|fund.?rais` | M&A / Fund-raise | `VETO` (merger/demerger/open offer/QIP launch) / `BIAS` (small bolt-on) | Dilution or arb-spread distortion breaks intraday models. |
| `litigation\|arbitration\|nclt\|insolvency\|ibc\|winding up\|strike\|lockout\|fire\|plant shutdown` | Litigation / Disaster | `VETO` (IBC/NCLT/plant shutdown/fire) / `BIAS` (material award/dismissal) | Verify SEBI 2:2:5 materiality (2% turnover, 2% net worth, or 5% 3-yr avg abs PAT). |
| `trading window\|newspaper\|loss of share\|duplicate share\|analyst.*meet\|investor.*meet\|esop\|allotment.*esop\|transcript\|audio recording\|voting result\|postal ballot` | Routine/Other | `IGNORE` | Drop before PDF download (subject to full-text hard-veto scan if downloaded). |

### Deterministic Hard-Veto List (`TOXIC_NO_TRADE` + `event_risk_veto=True`)

Strictly overrides any Tier 1 or Tier 2 LLM output (`final_veto = tier0_veto or llm.event_risk_veto`):

1. **F&O Ban:** Symbol present in today's `fo_secban.csv` (MWPL ≥ 95%).
2. **Results / Fundraise Today:** Financial results or fundraise board meeting scheduled today in `/api/event-calendar`.
3. **Governance Shock:** Statutory auditor, CEO, CFO, MD, or immediate KMP resignation filed in the last 24 hours.
4. **Regulatory / Insolvency / Disaster Shock:** Adverse SEBI, RBI, USFDA (Form 483/OAI/Import Alert), CCI, IT/ED/CBI search/raid, NCLT/IBC insolvency petition, credit rating default (`D`), major plant fire/shutdown, promoter pledge invocation (or pledge ≥ 50%), or trading halt.
5. **Surveillance Escalation:** Stock in **Short-Term ASM** (Stage 1/2; Stage 2 imposes 100% margin) or IBC/ICA surveillance (note: Long-Term ASM and ESM exclude F&O stocks).
6. **Corporate Action Ex-Date:** Ex-date today for split, bonus, rights, demerger, merger/open-offer, QIP launch, or special dividend ≥ 5% of price.
7. **Pre-Open Extreme / Illiquidity:** Pre-open `|preopen_gap_pct| > 6.0%` or `finalQuantity == 0`.
8. **Fail-Safe Stale Feeds:** `data_freshness_ok == False` on `event-calendar` or `fo_secban.csv` (set `event_risk_veto=True` or halt).

*(Directional bias on non-veto catalysts—post-release earnings, confirmed material order wins, rating changes, institutional block/bulk deals—is capped at ±20/100 downstream. Note: exact 2020–2026 Indian minute-by-minute intraday decay half-lives are **UNVERIFIED** and must be calibrated locally.)*

### Deterministic `fii_participant_regime` Formula

Excludes DII stock futures (structurally short as cash-portfolio hedges) and raw index options OI (ambiguous multi-leg spreads). Halves the score on monthly expiry (`T`) and rollover (`T-1`). *(Note: out-of-sample predictive power of exact thresholds on 2023–2026 Nifty intraday returns is **UNVERIFIED**; backtest free with 2–3 years of `fao_participant_oi_*.csv` + `yfinance`/NSE Nifty OHLC before locking.)*

```python
def compute_fii_participant_regime(
    oi_history: list[dict],  # last 6 trading days from fao_participant_oi_*.csv
    cash_history: list[dict],  # last 3 trading days from fiidiiTradeReact (INR Cr)
    is_expiry_or_rollover: bool,  # True on monthly expiry (T) and T-1
) -> tuple[str, dict]:
    if len(oi_history) < 6 or len(cash_history) < 3:
        return "NEUTRAL", {"reason": "INSUFFICIENT_HISTORY"}

    today, d5 = oi_history[-1], oi_history[-6]
    fii_l, fii_s = today["FII_idx_fut_long"], today["FII_idx_fut_short"]
    fii_long_pct = fii_l / max(fii_l + fii_s, 1)
    fii_net_5d_chg = (fii_l - fii_s) - (d5["FII_idx_fut_long"] - d5["FII_idx_fut_short"])

    cli_l, cli_s = today["Client_idx_fut_long"], today["Client_idx_fut_short"]
    fii_minus_client = fii_long_pct - (cli_l / max(cli_l + cli_s, 1))

    fii_cash_3d = sum(d["fii_net_cr"] for d in cash_history[-3:])
    total_inst_cash_3d = sum(d["fii_net_cr"] + d["dii_net_cr"] for d in cash_history[-3:])

    score = 0
    # 1. FII Index Futures Long % (weight +-2)
    score += (
        2
        if fii_long_pct >= 0.60
        else (
            1
            if fii_long_pct >= 0.50
            else (-2 if fii_long_pct <= 0.30 else (-1 if fii_long_pct <= 0.40 else 0))
        )
    )
    # 2. 5-day FII Net Futures Delta (weight +-2)
    score += (
        2
        if fii_net_5d_chg >= 25_000
        else (
            1
            if fii_net_5d_chg >= 10_000
            else (-2 if fii_net_5d_chg <= -25_000 else (-1 if fii_net_5d_chg <= -10_000 else 0))
        )
    )
    # 3. 3-day Cash Flow Confirmation (weight +-1)
    score += (
        1
        if (fii_cash_3d >= 2_500 and total_inst_cash_3d > 0)
        else (-1 if (fii_cash_3d <= -2_500 and total_inst_cash_3d < 0) else 0)
    )
    # 4. FII vs Client Contrarian Spread (weight +-1)
    score += 1 if fii_minus_client >= 0.15 else (-1 if fii_minus_client <= -0.15 else 0)

    if is_expiry_or_rollover:
        score = int(score * 0.5)
    regime = "RISK_ON" if score >= 3 else ("RISK_OFF" if score <= -3 else "NEUTRAL")
    return regime, {
        "score": score,
        "fii_long_pct": round(fii_long_pct, 3),
        "fii_net_5d_chg": fii_net_5d_chg,
        "fii_cash_3d_cr": round(fii_cash_3d, 1),
        "fii_minus_client": round(fii_minus_client, 3),
        "damped": is_expiry_or_rollover,
    }
```

---

## 7. Document processing & retrieval config

* **Financial Results (XBRL-First):** Parse NSE XBRL (`lxml` / `xml.etree.ElementTree`) for Integrated Filing – Financial (mandated same-day since April 1, 2025). Fall back to `attchmntText` + PDF extraction if pre-market XBRL lags.
* **PDF Extractor (Permissive Licenses Only):**
  * *Triage & bitmap rendering:* `pypdfium2==5.15.2` (Apache-2.0/BSD-3; F1=0.947 on 2026 RAG benchmark, millisecond speed, 300 DPI render via `scale=300/72`).
  * *Primary text & tables:* `pdfplumber==0.11.11` (MIT; strong ruled/borderless financial table geometry). Skip files over 15 MB unless flagged as high-priority catalyst.
  * *Complex layout fallback:* `docling==2.154.0` (MIT) invoked only in a memory-bounded subprocess (~1–2 GB RAM) when `pdfplumber` produces broken multi-column layouts or complex borderless tables.
  * *Rejected:* `PyMuPDF==2.2` (AGPL-3.0), `MinerU` (AGPL-3.0), `marker-pdf` (GPL-3.0 / CC-BY-NC-SA weights).
* **Selective CPU OCR Rule:**
  * *Engines:* `rapidocr==3.10.0` (Apache-2.0, ONNX Runtime CPU, no PyTorch) primary for English/numerals; `tesseract==5.5.4` (Apache-2.0, `eng+hin`) fallback for Hindi/Devanagari annexures (RapidOCR PP-OCRv5 Devanagari parity UNVERIFIED).
  * *Trigger (per page):* Run OCR when `pypdfium2` extracts under 50 non-whitespace chars, OR full-page raster images cover over 70% of page area with under 100 chars, OR garbage/CID chars (`�`, `(cid:...)`) exceed 20%.
  * *Latency/RAM Guard:* Apply OCR selectively to DSC-exempt scanned PDFs flagged by Tier 0 as Regulatory, Auditor/KMP Resignation, Order Win, or Litigation, capped at the **first 3 pages** (exact 2026 scanned-% and NEAPS upload size cap UNVERIFIED).
* **Chunking Strategy:**
  * *Short Reg 30 filings (≤ 600 tokens):* Keep intact as 1 chunk.
  * *Long reports (over 600 tokens):* Heading/section-aware split, then prose sub-splits at **350–450 tokens** with **50-token overlap** (respects 512-token context limit).
  * *Tables:* Never split mid-row; serialize as Markdown preceded by nearest heading/caption. If over 450 tokens, split by row groups repeating the header row.
  * *Context Prefix:* Prepend `[SYMBOL | FILING_CATEGORY | DATE | SECTION]` to text fed to both embedder and `tsvector`.
* **Embedding Model (CPU):** Quantized int8 ONNX `BAAI/bge-base-en-v1.5` (`Qdrant/bge-base-en-v1.5-onnx-Q`, 768-dim, 0.21 GB, MIT, MTEB 53.25) via `fastembed==0.9.1` (Apache-2.0, Python 3.14 supported since v0.8.1+, auto query prefix via `query_embed()`). Drop to `BAAI/bge-small-en-v1.5` (384-dim, 0.067 GB) only on tight 8 GB RAM laptops. Reject `bge-large-en-v1.5` (1.20 GB, ~3× CPU latency for ~1.0 MTEB point) and `bge-m3` (~2 GB+). *(Hardware-specific CPU throughput is UNVERIFIED; benchmark on 50 real NSE filings.)*
* **Sparse Retrieval:** PostgreSQL 18 native full-text search via generated `TSVECTOR` combining `to_tsvector('simple', content) || to_tsvector('english', content)` (preserves exact Indian financial acronyms like `EBITDA`, `Q3FY26`, `PAT`, `₹` alongside stemmed words), indexed with GIN, scored via `ts_rank_cd` + `websearch_to_tsquery`. Skip ParadeDB `pg_search` (AGPL-3.0) and `rank_bm25`. Optional `bm25s==0.3.16` (9.5–454× faster than `rank_bm25`, licence UNVERIFIED from PyPI snippet) only if in-memory rescoring is added later.
* **Hybrid Fusion & Reranker:**
  * *Fusion:* Reciprocal Rank Fusion (**RRF**, $k=60$) combining top-20 dense cosine hits and top-20 sparse `ts_rank_cd` hits → final top-8 chunks.
  * *Reranker:* **No by default** when filtered chunks ≤ 25. Gate `Xenova/ms-marco-MiniLM-L-6-v2` (Apache-2.0, 22.7M params, 0.08 GB ONNX in `fastembed`, ~55–150 ms CPU) to trigger **only when filtered candidates exceed 25 chunks** (rerank top-20 RRF → top-5). Skip `bge-reranker-v2-m3` (1.04 GB+, too slow on CPU) and `jina-reranker-v2` (CC-BY-NC-4.0).
* **`pgvector` Settings (`pgvector==0.8.7`):** Store as `halfvec(768)` (~1.5 KB/row; ~750 MB for 500k chunks). Because `WHERE symbol = $1 AND published_at >= now() - interval '36 hours'` yields only 10–60 chunks, use a **composite B-tree index `(symbol, published_at DESC)`** + exact cosine distance (`<=>`) for under 1.5 ms latency and 100% recall—**skip HNSW on the intraday path**. Add HNSW (`USING hnsw (embedding halfvec_cosine_ops) WITH (m = 16, ef_construction = 64)`, `SET hnsw.iterative_scan = 'relaxed_order'`, `SET hnsw.ef_search = 64`) only if unfiltered cross-stock historical search is added later.

```toml
# config/retrieval.toml (consolidated)
[pdf]
xbrl_first = true; triage_engine = "pypdfium2"; primary_extractor = "pdfplumber"
fallback_extractor = "docling"; render_dpi = 300; max_file_mb = 15

[ocr]
primary_engine = "rapidocr"; hindi_fallback_engine = "tesseract" # lang="eng+hin"
min_chars_per_page = 50; max_garbage_ratio = 0.20; min_image_coverage_ratio = 0.70; max_ocr_pages = 3

[chunking]
strategy = "heading_section_aware"; intact_doc_max_tokens = 600
target_chunk_tokens = 400; overlap_tokens = 50; keep_tables_intact = true

[embeddings]
runtime = "fastembed"; model_name = "BAAI/bge-base-en-v1.5"; dimensions = 768; pgvector_type = "halfvec(768)"

[retrieval]
sparse_engine = "postgres_fts_simple_english"; filter_window_hours = 36
fusion = "rrf"; rrf_k = 60; dense_top_k = 20; sparse_top_k = 20; final_top_k = 8
reranker_model = "Xenova/ms-marco-MiniLM-L-6-v2"; reranker_trigger_min_candidates = 25

[pgvector_optional_hnsw]
enabled = false; m = 16; ef_construction = 64; ef_search = 64; iterative_scan = "relaxed_order"
```

---

## 8. Scoring strategy

### 3-Tier Scoring Funnel (Estimated Share of 50–300 Daily Filings)

1. **Tier 0 — Deterministic Rules & Regex (~50–60% resolved; under 5 ms/filing, ₹0):** Auto-`NEUTRAL` clerical notices and hard-veto `TOXIC_NO_TRADE` events (Section 6).
2. **Tier 1 — Local CPU Classifier (~15–20% resolved; ~50–150 ms/filing, ₹0):** `ProsusAI/finbert` (110M params, ~400 MB RAM via `onnxruntime` INT8) or `MoritzLaurer/DeBERTa-v3-small` zero-shot NLI on headline + first 400 tokens. Auto-resolve **only** if softmax confidence ≥ 0.85 and zero Tier 0 conflict flags. Enable only after calibrating the 0.85 threshold on 100+ labeled NSE filings (exact Indian SEBI LODR accuracy is **UNVERIFIED**; FinBERT lacks native Indian idioms like lakh/crore, QIP, OFS, demerger).
3. **Tier 2 — LLM Classifier (~20–30% remainder; ~5–25 stocks/day, ₹0):** Handles multi-filing conflicts, earnings/guidance nuance, M&A/demergers, materiality vs. market cap, and Tier 1 confidence under 0.85.

### Chosen Models, Fallbacks & Paid Benchmark

| Role | Backend & Model | Free Limits / Cost | Privacy & Notes |
| --- | --- | --- | --- |
| **Primary (Tier 2)** | **Groq Free Tier**: `qwen/qwen3.8-27b` or `openai/gpt-oss-120b` *(fallback: `llama-3.1-8b-instant`)* | ₹0 permanent (30 RPM, 1K RPD, 8K TPM, 200K TPD; `llama-3.1-8b`: 14.4K RPD, 500K TPD) | No default retention/training (ZDR toggle available). Pace requests under 8K TPM; cached prefix tokens excluded from rate limits. Keep model IDs configurable (quarterly deprecations). |
| **Secondary Cloud** | **Google Gemini API Free Tier**: `gemini-3.5-flash-lite` *(alt: `gemini-3.8-flash`)* | ₹0 permanent (exact late-2026 RPM/RPD in AI Studio dashboard **UNVERIFIED**; legacy Flash 10–15 RPM / 1,500 RPD) | Unpaid tier prompts may be logged/used to improve Google products—safe because NSE filings are public data (never send PII/account data). |
| **Offline CPU Fallback** | **Ollama**: `qwen3:4b` Q4_K_M (~2.5 GB RAM; `qwen3:8b` ~5.2 GB on 16 GB RAM) with `/no_think` | ₹0 permanent, 100% private | ~8–15 tok/s on consumer x86/ARM CPUs (~15–35 s gen + 15–45 s prompt eval for 3.5K tokens; exact 4-core ARM VM tok/s **UNVERIFIED**). Cap at 90 s timeout. |
| **Rejected Free Tiers** | OpenRouter `:free` (50 RPD, rotating IDs), Cerebras (30-day $5 trial + card), GitHub Models (retired Jul 30, 2026) | Disqualified | Violate permanent zero-budget / capacity rules. |
| **Cheapest Paid Benchmark** | **Claude Haiku 5.5** real-time + 5m prompt cache ($0.10 in / $0.50 out / MTok ≤ 100K; 5m cache write $0.125, read $0.01) | **₹45/mo** ($0.48) at 50 stocks/day unfiltered; **₹14/mo** ($0.15) after Tier 0+1; **₹72/mo** at 80 stocks/day *(Sonnet 5.5 ₹888/mo; Opus 5.5 ₹1,775/mo)* | Deferred under ₹0 rule. **Anthropic Batch API rejected** for 08:00–09:05 IST due to 24-hour SLA tail latency. Beware 5× price jump if any single prompt exceeds 100K tokens. |

### Static Cached System Prompt & Flat Output JSON Schema

Pass the JSON Schema **only** via the API parameter (`response_format` on Groq, `response_schema` + `response_mime_type="application/json"` on Gemini, `format=CatalystScore.model_json_schema()` GBNF grammar with `temperature=0` on Ollama, `output_config.format` on Claude)—never duplicate the schema inside the prompt text. Wrap input chunks in `<filing id="NSE_12345">...</filing>` XML tags.

```text
You are a strict NSE India corporate-filing catalyst classifier for intraday equities.
Rules:
1. Use ONLY facts explicitly stated in the <filing id="..."> blocks. Never invent numbers, dates, or external context. Never perform math.
2. Output strictly valid JSON matching the provided schema.
3. Rubric:
  - TOXIC_NO_TRADE (event_risk_veto=true): SEBI enforcement/raid, auditor/CFO abrupt resignation, default/insolvency, trading halt, major plant disaster, unquantifiable governance shock. Overrides any bullish filing.
  - STRONG_BULLISH / STRONG_BEARISH: Material earnings/margin shock, large contract win/loss, accretive/dilutive M&A/demerger, major regulatory approval/ban.
  - MILD_BULLISH / MILD_BEARISH: Incremental capex, minor contract, routine rating shift.
  - NEUTRAL: Clerical/routine notices (analyst meet, share cert loss, trading window, ESOP) or insufficient facts.
4. Confidence: 0.0-0.3 ambiguous/conflicting, 0.4-0.6 moderate, 0.7-0.85 clear material catalyst, 0.9-1.0 unambiguous headline shock.
5. Multi-filing conflict: TOXIC_NO_TRADE wins; otherwise weigh the most material filing, reduce confidence by 0.25, and cite all relevant filing IDs.
6. cited_filing_ids MUST contain only exact IDs from the input tags (empty only if NEUTRAL). summary_rationale <= 280 chars.

Examples:
- Input: <filing id="F1">Resignation of Statutory Auditor M/s ABC effective immediately citing lack of info.</filing>
  Output: {"catalyst_direction":"TOXIC_NO_TRADE","catalyst_confidence":0.95,"event_risk_veto":true,"cited_filing_ids":["F1"],"summary_rationale":"Immediate statutory auditor resignation citing lack of information creates severe governance and halt risk."}
- Input: <filing id="F2">Intimation of Schedule of Analyst/Institutional Investor Meet on Dec 2.</filing>
  Output: {"catalyst_direction":"NEUTRAL","catalyst_confidence":0.90,"event_risk_veto":false,"cited_filing_ids":["F2"],"summary_rationale":"Routine investor meeting intimation with no material financial disclosure."}
- Input: <filing id="F3">Award of Rs 1,850 crore turnkey transmission order from PGCIL executable in 24 months.</filing>
  Output: {"catalyst_direction":"STRONG_BULLISH","catalyst_confidence":0.80,"event_risk_veto":false,"cited_filing_ids":["F3"],"summary_rationale":"Large Rs 1,850 Cr PGCIL transmission order provides strong multi-year revenue visibility."}
```

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["catalyst_direction", "catalyst_confidence", "event_risk_veto", "cited_filing_ids", "summary_rationale"],
  "properties": {
    "catalyst_direction": {"type": "string", "enum": ["STRONG_BULLISH", "MILD_BULLISH", "NEUTRAL", "MILD_BEARISH", "STRONG_BEARISH", "TOXIC_NO_TRADE"]},
    "catalyst_confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
    "event_risk_veto": {"type": "boolean"},
    "cited_filing_ids": {"type": "array", "items": {"type": "string"}},
    "summary_rationale": {"type": "string", "maxLength": 280}
  }
}
```

### Validation, Retry & Spend/Quota Circuit Breaker

1. **Parse:** `CatalystScore.model_validate_json(raw)` (Pydantic v2; catches Gemini ignoring `maxLength` or truncated `max_tokens` output).
2. **Anti-Hallucination Checks:**
   * `set(cited_filing_ids).issubset(input_filing_ids)` AND `len(cited_filing_ids) >= 1` whenever `catalyst_direction != "NEUTRAL"`.
   * Enforce `0.0 <= catalyst_confidence <= 1.0` and `len(summary_rationale) <= 280`.
   * If `catalyst_direction == "TOXIC_NO_TRADE"`, force `event_risk_veto = True`; always compute `final_veto = tier0_veto or out.event_risk_veto`.
   * Reject rationales containing `%` or `₹` numbers not present as substrings in the input chunks.
3. **Retry & Fallback:** On parse/guardrail failure → **max 1 retry** appending the exact error message (or failover to secondary provider on HTTP 429/5xx). On second failure → emit `NEUTRAL` (`catalyst_confidence=0.0`, `event_risk_veto=tier0_veto`, `status="DEGRADED_NEUTRAL"`) and log raw output to `llm_call_logs`.
4. **Spend & Quota Cap:** Track `calls_used`, `tokens_used`, and `est_cost_usd` in Postgres `llm_call_logs`. Enforce `DAILY_USD_CAP = 0.00` and 20% headroom soft caps (Groq: 800 RPD / 160K TPD). Exhaustion trips failover to Ollama → `NEUTRAL` (Tier 0 vetoes unaffected).

### Zero-Budget Evaluation Plan

* **Retrieval Gold Set (`ranx==0.3.21` in `pytest`, fallback `ir-measures==0.4.3`):** 100 hand-verified queries over 40–50 real NSE filings across 5 categories (15–20% scanned and table-heavy PDFs) with ground-truth `chunk_id`s in JSONL qrels. Gate on **Recall@5** (primary), **Recall@10**, and **MRR@10**.
* **Classification Gold Set (`scikit-learn`):** Collect 1,000–2,000 historical F&O filings (3–6 months) paired with `yfinance` / Bhavcopy Nifty-adjusted next-session excess returns (strictly aligning post-15:30 IST filings to $T+1$ open to prevent lookahead bias) for silver labels, then manually audit a stratified **250–300 row gold set** (≥ 30–40/class, ≥ 30 `TOXIC_NO_TRADE` cases). Benchmark all 5 stacks (Tier 0 alone, Tier 0+FinBERT, Groq `qwen3.8-27b`, Gemini `3.5-flash-lite`, Ollama `qwen3:4b`) in 1 day's free quota on **Macro-F1**, **`TOXIC_NO_TRADE` recall (target ≥ 95%)**, **ECE/Brier calibration**, and **`STRONG_*` directional hit rate**.

---

## 9. Storage & caching

### Unified PostgreSQL 18 DDL (6 Core Tables)

Unifies Chunk 1E's schema with Chunk 1C's `HALFVEC(768)` + combined `simple || english` `tsvector` + deferred HNSW, and Chunk 1B/1D/1E's merged scorecard enums.

```sql
CREATE EXTENSION IF NOT EXISTS vector; -- pgvector==0.8.7

CREATE TABLE attachments (
    sha256            CHAR(64) PRIMARY KEY,
    local_path        TEXT NOT NULL,
    mime_type         TEXT NOT NULL DEFAULT 'application/pdf',
    size_bytes        INTEGER NOT NULL CHECK (size_bytes >= 0),
    first_seen_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE announcements (
    id                UUID PRIMARY KEY DEFAULT uuidv7(),
    source            TEXT NOT NULL,               -- 'nse_corp_ann', 'nse_rss', 'bse_ann'
    external_id       TEXT NOT NULL,
    symbol            TEXT NOT NULL,
    published_at      TIMESTAMPTZ NOT NULL,
    subject           TEXT NOT NULL,
    category          TEXT,
    attachment_sha256 CHAR(64) REFERENCES attachments(sha256),
    raw_payload       JSONB NOT NULL,
    ingested_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source, external_id)
);
CREATE INDEX idx_ann_symbol_pub ON announcements (symbol, published_at DESC);

CREATE TABLE extracted_texts (
    attachment_sha256 CHAR(64) REFERENCES attachments(sha256) ON DELETE CASCADE,
    extractor_version TEXT NOT NULL,               -- e.g., 'xbrl_v1', 'pdfplumber_rapidocr_v1'
    page_count        SMALLINT NOT NULL,
    char_count        INTEGER NOT NULL,
    ocr_used          BOOLEAN NOT NULL DEFAULT FALSE,
    text_body         TEXT NOT NULL,
    status            TEXT NOT NULL CHECK (status IN ('OK', 'EMPTY_OCR_NEEDED', 'FAILED')),
    extracted_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (attachment_sha256, extractor_version)
);

CREATE TABLE document_chunks (
    id                UUID PRIMARY KEY DEFAULT uuidv7(),
    attachment_sha256 CHAR(64) NOT NULL REFERENCES attachments(sha256) ON DELETE CASCADE,
    symbol            TEXT NOT NULL,
    published_at      TIMESTAMPTZ NOT NULL,
    filing_category   TEXT,
    page_start        SMALLINT,
    page_end          SMALLINT,
    section_title     TEXT,
    is_table          BOOLEAN NOT NULL DEFAULT FALSE,
    ocr_used          BOOLEAN NOT NULL DEFAULT FALSE,
    token_count       INTEGER NOT NULL DEFAULT 0,
    chunker_version   TEXT NOT NULL,
    chunk_idx         INTEGER NOT NULL,
    content           TEXT NOT NULL,
    embedding         HALFVEC(768) NOT NULL,       -- 384 if using bge-small-en-v1.5
    tsv               TSVECTOR GENERATED ALWAYS AS (
                          to_tsvector('simple', content) || to_tsvector('english', content)
                      ) STORED,
    UNIQUE (attachment_sha256, chunker_version, chunk_idx)
);
CREATE INDEX idx_chunks_sym ON document_chunks (symbol, published_at DESC);
CREATE INDEX idx_chunks_tsv ON document_chunks USING gin (tsv);
-- Optional HNSW: create ONLY if running unfiltered cross-stock historical queries:
-- CREATE INDEX idx_chunks_hnsw ON document_chunks USING hnsw (embedding halfvec_cosine_ops) WITH (m = 16, ef_construction = 64);

CREATE TABLE catalyst_scorecards (
    trade_date              DATE NOT NULL,
    symbol                  TEXT NOT NULL,
    catalyst_direction      TEXT NOT NULL CHECK (catalyst_direction IN (
                                'STRONG_BULLISH','MILD_BULLISH','NEUTRAL','MILD_BEARISH','STRONG_BEARISH','TOXIC_NO_TRADE')),
    catalyst_confidence     NUMERIC(4,3) NOT NULL CHECK (catalyst_confidence BETWEEN 0 AND 1),
    event_risk_veto         BOOLEAN NOT NULL DEFAULT FALSE,
    fii_participant_regime  TEXT NOT NULL CHECK (fii_participant_regime IN ('RISK_ON','NEUTRAL','RISK_OFF')),
    status                  TEXT NOT NULL CHECK (status IN ('OK','DEGRADED_RULE_ONLY','DEGRADED_NEUTRAL')),
    completeness            NUMERIC(4,3) NOT NULL CHECK (completeness BETWEEN 0 AND 1),
    data_freshness_ok       BOOLEAN NOT NULL DEFAULT TRUE,
    score_source            TEXT NOT NULL CHECK (score_source IN ('DETERMINISTIC','LLM_VERIFIED','FALLBACK_NEUTRAL')),
    payload                 JSONB NOT NULL,        -- veto_reasons, filing_category, preopen_gap_pct, preopen_imbalance_ratio, expiry_rollover_flag, cited_filing_ids, summary_rationale, missing_inputs
    run_id                  UUID NOT NULL,
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (trade_date, symbol)
);

CREATE TABLE llm_call_logs (
    id                UUID PRIMARY KEY DEFAULT uuidv7(),
    run_id            UUID NOT NULL,
    trade_date        DATE NOT NULL,
    symbol            TEXT,
    provider          TEXT NOT NULL,
    model             TEXT NOT NULL,
    prompt_sha256     CHAR(64) NOT NULL,
    input_tokens      INTEGER NOT NULL DEFAULT 0,
    output_tokens     INTEGER NOT NULL DEFAULT 0,
    latency_ms        INTEGER NOT NULL,
    used_fallback     BOOLEAN NOT NULL DEFAULT FALSE,
    est_cost_usd      NUMERIC(10,6) NOT NULL DEFAULT 0,
    error_code        TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_llm_logs_date ON llm_call_logs (trade_date, symbol);
```

* **Retention:** Keep `catalyst_scorecards` and `llm_call_logs` indefinitely (~50 MB/year). Prune `document_chunks` embeddings after 180 days; retain `announcements` and `extracted_texts` for 2 years for backtesting.
* **Valkey 8.1 Hot Cache:**
  * `catalyst:{YYYYMMDD}:{symbol}` — serialized JSON via `orjson`/`msgspec`, **TTL 129,600 s (36 hours)**. Written via pipeline `SET ... EX`.
  * `catalyst:{YYYYMMDD}:_meta` — manifest (`completed_at`, `degraded_count`, `universe_size`, `schema_version`, `overall_health`: `GREEN | PARTIAL | HALT`), **TTL 36 hours**. Live engine treats missing key, stale `trade_date`, or `overall_health == "HALT"` as `TRADING_HALTED`.
* **HTTP Response Caching:** `hishel==2.0.0` (`AsyncSqliteStorage` or Valkey) for `httpx` endpoints; 40-line Valkey/SQLite conditional-GET (`If-None-Match` / `If-Modified-Since` → 304 skip) wrapper for `curl_cffi` (short 60–120 s TTL for announcement lists; never long-cache pre-open).
* **Atomic Local JSON Snapshot Fallback:** Write `data/snapshots/catalyst_{YYYYMMDD}.json.tmp` → `fsync` → `os.replace` to `catalyst_{YYYYMMDD}.json`. If Valkey is unreachable, the live engine reads the snapshot iff `trade_date == today`, else defaults to `NEUTRAL`.
* **Local SSD PDF Storage:** Content-addressed `data/pdfs/{sha256[:2]}/{sha256}.pdf` (~20–80 filings/day ≈ 3–12 GB/year). Never store PDFs in Postgres `BYTEA`. Prune raw PDFs older than 365 days after verifying `extracted_texts` exists.

---

## 10. Testing & observability plan

### Zero-Cost Testing Plan (₹0)

1. **Golden Fixtures & Snapshot Assertions:** Record sanitized real NSE JSON responses and 10–15 representative PDFs (earnings, board meeting, M&A, scanned image-only, malformed/encrypted) in `tests/fixtures/golden/`; assert parsed models with `syrupy`.
2. **Schema-Drift Detection & Nightly Canary:** Validate raw NSE payloads with Pydantic v2 strict types on required fields and `extra="allow"` + logging/counting `model_extra` (`schema_drift_extra_fields_total`) so benign NSE UI field additions do not halt trading while broken required fields fail fast. Run a free local `cron`/systemd canary at **22:00 IST** against 3 live NSE endpoints; alert via Telegram Bot on drift.
3. **Offline HTTP & LLM Replay:** Use `respx==0.23.0` for `httpx` mocks, a `FakeCurlSession` protocol for `curl_cffi` (since `respx` and `vcrpy` do not intercept `libcurl`), and a `ScoringBackend` protocol with `FakeScoringLLM` (valid JSON, malformed JSON, timeout, HTTP 429) plus a JSONL cassette recorder/replayer keyed by `sha256(model + prompt)`.
4. **Property-Based Fuzzing (`hypothesis`):** Fuzz announcement parsers (Unicode/Hindi/HTML entities, missing dates, zero/negative OI, truncated JSON) and PDF text normalizers (null bytes, surrogate pairs, empty pages) ensuring typed `ParseError`—never unhandled crashes.
5. **Deterministic RAG & Integration Tests:** Run against real local PostgreSQL 18 + Valkey 8.1 (never mock Postgres with SQLite). Assert Recall@5 ≥ 0.90 on a 30-pair offline CI subset (and full 100-query `ranx` gold set on retrieval changes).
6. **Simulated-Clock Morning DAG Replay:** Drive the full DAG (08:00–09:12 IST) on the injectable simulated `Clock` across 4 mandatory scenarios: (1) green run finishes before 09:05 + 09:11 merge; (2) NSE PDF host hangs → hits 09:05 deadline → unscored symbols become `DEGRADED_NEUTRAL`; (3) 100% LLM failure → deterministic rule-only fallback; (4) Valkey down → atomic JSON snapshot fallback verified.

### Observability & Alerting Plan (₹0)

Emit structured JSON logs (`structlog`, correlated by `run_id` and `trade_date`, avoiding high-cardinality `symbol`/`sha256` Prometheus labels) and 8 core `prometheus-client` metrics (run-scoped Gauges for morning batches) shipped to **Grafana Cloud Free**, paired with **Sentry Developer Free** (on-demand billing OFF), **Healthchecks.io Free**, and **Telegram Bot**. *(Starting thresholds below are engineering defaults — **UNVERIFIED**, calibrate after 20 trading days.)*

| Metric / Signal | Type | Alert / Halt Threshold |
| --- | --- | --- |
| `phase1_stage_duration_seconds{stage}` | Histogram | Warn > 75% stage budget; page > 95% |
| `phase1_data_freshness_seconds{source}` | Gauge | Alert > 900 s at 08:55 IST; > 600 s intraday |
| `phase1_rows_ingested_total{source}` | Gauge/Counter | Alert if 0 rows on trading day or > 80% drop vs. 20-day median |
| `phase1_pdf_extract_failure_ratio` | Gauge | Alert if > 0.10 (10%) fail extraction or yield under 50 chars |
| `phase1_llm_fallback_ratio` | Gauge | Alert if > 0.15 (15%) degrade to rules/`NEUTRAL` |
| `phase1_circuit_breaker_state{origin}` | Gauge (0/1/2) | Immediate Telegram alert if `2` (open) during 08:00–09:12 IST |
| `phase1_neutral_degraded_symbols` | Gauge | Alert if > 0 at 09:05; set `TRADING_HALTED=1` if > 25% of universe or core risk feed missing |
| `phase1_run_completed_timestamp` + Healthchecks.io ping | Dead-man's switch | Alert at 09:05:30 IST (base) / 09:12:30 IST (pre-open) and every 1–5 min during 08:00–16:00 IST |

---

## 11. Infrastructure & broker recommendation (from 1F)

### Final ₹0 Deployment Blueprint

| Component | Service / Plan | Monthly Cost | Key Free-Tier Limits | Primary Risk | Cheapest Fallback |
| --- | --- | --- | --- | --- | --- |
| **Execution VM + Static IPv4** | OCI Always Free `ap-mumbai-1`, `VM.Standard.A1.Flex` (2 OCPU, 8–12 GB RAM, Ubuntu 24.04 ARM64, PAYG) + Reserved IPv4 | ₹0 | 1,500 OCPU-hr & 9,000 GB-hr/mo (2 OCPU / 12 GB 24×7); 200 GB block (47–50 GB boot); 10 TB egress; Reserved IPv4 | Strict international card check; Mumbai 1-AD A1 capacity; 7-day idle reclaim if not PAYG; no paid SLA | Home PC + BSNL static IP (₹100–200/mo) or static-IP proxy (₹200–250/mo) |
| **Research Node** | Developer's own PC (residential IP) | ₹0 | Local CPU/RAM; home broadband | Local power/disk outage (non-critical off-hours) | Second OCI A1 VM (split 1+1 OCPU) for non-NSE tasks only |
| **Broker API + Data** | **Upstox API** *(alt: **Shoonya**)* | ₹0 API (+ brokerage) | Free orders + WebSocket + historical; 10 req/s orders | Daily 2FA token expiry; ~1/wk static IP change limit | Angel One SmartAPI (₹0) or FYERS Std (₹0, 5 req/s, 5k/day) |
| **Alerts & Dead-Man's Switch** | Healthchecks.io Free + Telegram Bot | ₹0 | 20 IST-aware cron checks; unlimited Telegram | Telegram API throttle/block | Better Stack Free (10 monitors) |
| **Errors & Metrics** | Sentry Developer Free + Grafana Cloud Free | ₹0 | 5,000 errors/mo (email alert); 10k metrics, 50 GB logs, 14-day retention | Error loop burning 5k quota (disable overages) | OCI Monitoring Free (500M points) |
| **5-Year Immutable Audit Log** | OCI Object Storage Always Free + Locked Retention Rule | ₹0 | 20 GB combined Free-only (10 GB/tier on PAYG), 50k API req/mo; true WORM | > 20 GB on Free-only deletes objects; same-cloud risk | Local encrypted copy + Backblaze B2 (10 GB free) |
| **Daily Postgres Backups** | Cloudflare R2 Free Tier (14–30d rolling encrypted `pg_dump`) | ₹0 | 10 GB-mo, 1M Class A, 10M Class B, ₹0 egress | Overages billed automatically > 10 GB ($0.015/GB-mo) | Backblaze B2 (10 GB free, 3× free egress) |
| **Secrets Management** | `sops` + `age` | ₹0 | Unlimited Git-encrypted secrets; local binary | Losing `/etc/tradeassist/age.key` (keep offline backup) | OCI Vault Always Free (150 secrets, 20 HSM keys) |
| **CI & Deployment** | GitHub Actions Free (Private Repo) + SSH/Compose build on VM | ₹0 | 2,000 Linux min/mo; 500 MB Packages; 10 GB cache | Private GHCR soft-billing could end (30d notice) | Self-hosted runner on OCI VM (₹0) |

### OCI Provisioning & Broker Ranking Summary

* **OCI Setup:** Sign up with an international card selecting permanent Home Region `ap-mumbai-1`, set a ₹1/month budget alert, upgrade to PAYG (zero spend within Always Free shapes), create `VM.Standard.A1.Flex` (2 OCPU, 8–12 GB RAM, 50 GB boot), allocate a Reserved Public IPv4 (`tradeassist-static-ip`), detach ephemeral IP and attach reserved IP on the primary VNIC, restrict VCN/UFW inbound strictly to port `22/TCP` from home IP (or WireGuard/Tailscale), and whitelist the IP in the broker portal.
* **Broker Cost Ranking (Nov 2026):** (1) Flattrade (₹0 API, ₹0 F&O, equity intraday UNVERIFIED), (2) **Shoonya** (₹0 API/data, ₹5 or 0.03% equity intraday), (3) **Upstox** (₹0 API/WebSocket/historical, clean Python SDK, ₹20 or 0.05%, ₹10 promo expiry conflicting), (4) Angel One SmartAPI (₹0 API/data, ₹20/order, % cap UNVERIFIED), (5) FYERS Std (₹0 within 5 req/s & 5k/day), (6) Kotak Neo (₹0 quotes, ₹10/order after 30d; historical UNVERIFIED), (7) Alice Blue (₹0 API, ₹20 or 0.05%), (8) 5paisa (₹20/order, ₹300/yr AMC, API fee UNVERIFIED). **Avoid paid APIs:** Zerodha Connect (₹500/mo; Personal ₹0 has no market data), Dhan Data API (₹499+GST/mo), Groww (₹499+GST/mo).

### Impact on Overall Project Plan

* **Hosting & Network Boundary:** Replaces the original AWS `ap-south-1` deployment (~₹3,400/mo) with a zero-cost **home PC (Research) → OCI Mumbai ARM64 (Execution)** split. Pre-market scorecards computed on the home PC (residential IP) must sync to OCI Mumbai Valkey/Postgres over an encrypted tunnel (WireGuard/Tailscale/SSH) by 09:05 / 09:12 IST.
* **Intraday NSE Polling Dependency:** Because OCI datacenter IPs face Akamai 403s on `www.nseindia.com`, Stage 5 intraday announcement polling (09:15–15:30 IST) requires the home PC to remain awake during market hours—otherwise intraday polling falls back to `nsearchives.nseindia.com` RSS (`Online_announcements.xml`, resilient on cloud IPs) or static pre-market scorecards.
* **ARM64 Build Verification:** All execution-node Python 3.14 wheels (broker SDK, `pydantic`, `valkey`/`redis`, `psycopg`/`asyncpg`, `prometheus-client`, `structlog`) must have `linux/aarch64` builds.
* **Audit & Backup Compliance:** Satisfies 5-year append-only audit retention natively via OCI's compliance-grade locked Retention Rule (< 5 GB over 5 years) while keeping off-Oracle 3-2-1 database disaster recovery on R2.

---

## 12. Pinned dependency additions

*(Versions and release dates strictly as reported across chunks 1A–1F; items without a verified Nov 2026 PyPI pin preserve `UNVERIFIED`.)*

### Research Node (Home PC — NSE ingestion, PDF/OCR, embeddings, scoring)

* `curl_cffi==0.17.0` (2026-10-25) — Chrome TLS/HTTP2 async NSE/BSE client
* `aiolimiter==1.3.0` (2026-09-07) [MIT] — Per-host leaky-bucket rate limiter
* `tenacity==9.2.1` (2026-10-07) [Apache-2.0] — Exponential backoff with jitter
* `purgatory==3.0.2` (2026-11-11) [MIT] — Native async circuit breaker (Python 3.14/3.15)
* `hishel==2.0.0` (2026-11-05) [BSD-3-Clause] — HTTP caching for `httpx` endpoints
* `pypdfium2==5.15.2` (Nov 2026) [Apache-2.0/BSD-3] — Fast PDF text triage & 300 DPI rendering
* `pdfplumber==0.11.11` (2026-11-20) [MIT] — Primary digital PDF text & financial table extraction
* `docling==2.154.0` (2026-11-26) [MIT] — Selective fallback for complex multi-column PDF layouts
* `rapidocr==3.10.0` (2026-10-08) [Apache-2.0] — Primary ONNX CPU OCR *(Python 3.14 wheel UNVERIFIED)*
* `tesseract==5.5.4` (2026-10-28, system binary + `pytesseract` wrapper; wrapper pin UNVERIFIED) [Apache-2.0] — Bilingual `eng+hin` OCR fallback
* `lxml` *(exact Nov 2026 pin UNVERIFIED)* — NSE XBRL financial parsing
* `fastembed==0.9.1` (2026-10-24) [Apache-2.0] — Quantized ONNX `BAAI/bge-base-en-v1.5` & optional `Xenova/ms-marco-MiniLM-L-6-v2` (Python 3.14 fixed in v0.8.1+)
* `onnxruntime` *(exact pin UNVERIFIED)* — Tier 1 `ProsusAI/finbert` CPU inference
* `groq`, `google-genai`, `ollama` *(exact pins UNVERIFIED)* — Tier 2 LLM scoring clients (`anthropic>=0.40` deferred)
* `bm25s==0.3.16` (2026-10-28, optional offline rescorer; licence UNVERIFIED from snippet)
* `pgvector==0.8.7` (2026-10-01, Postgres 18 extension) [PostgreSQL Licence] — `halfvec(768)` + iterative scan

### Execution Node (OCI Mumbai ARM64 — live scorecard consumption, broker execution, telemetry)

* `pydantic>=2.9` *(exact Nov 2026 pin UNVERIFIED)* — Strict scorecard & ingestion schema validation
* `prometheus-client` *(exact Nov 2026 patch UNVERIFIED)* [Apache-2.0] — 8 core pipeline/execution metrics
* `structlog` *(exact pin UNVERIFIED)* [MIT/Apache-2.0] — Structured JSON logging
* `upstox-python` *(or Shoonya / `fyers-apiv3` / `smartapi-python`; exact pins UNVERIFIED)* — ₹0 broker order & market data SDK
* `sops` + `age` *(CLI binaries; exact pins UNVERIFIED)* — Git-encrypted secrets management
* Core services: PostgreSQL 18, Valkey 8.1

### Dev & Evaluation

* `respx==0.23.0` (2026-04-07) [BSD-3-Clause] — `httpx` test mocking
* `ranx==0.3.21` (2025-08-07) [MIT] — Retrieval IR metrics (`Recall@5/10`, `MRR@10`) *(Python 3.14 / Numba wheel UNVERIFIED; drop-in pure-Python backup: `ir-measures==0.4.3`, 2025-11-25, Apache-2.0)*
* `pytest`, `hypothesis`, `syrupy`, `yfinance`, `scikit-learn` *(exact Nov 2026 pins UNVERIFIED)* — Unit/property/snapshot testing & zero-budget classification evaluation

---

## 13. Conflicts found between reports and how they were resolved (or left open)

| # | Conflict Area | Disagreement Across Chunks | Resolution (Precedence Applied) | Status |
| --- | --- | --- | --- | --- |
| 1 | **Pre-open close time & pipeline cutoff** | **1A** cites 09:07–09:08 random close (fetch 09:06:30/09:08:15); **1E/1D** assume hard 09:05 cutoff. **1B** cites **Sept 7, 2026** NSE rule moving random close to **09:08–09:10 IST** (fetch 09:10:45–09:11:30). | **Newer rule wins (1B):** Keep **09:05 IST** hard deadline for heavy Stages 1–3 (EOD, filings, LLM), and add deterministic zero-LLM **Stage 4** pre-open merge at **09:10:45–09:11:30 IST** (flush ≤ 09:12:00). | Resolved |
| 2 | **PDF extractor & OCR engine** | **1B/1D** suggest `PyMuPDF` (`fitz`) + `pytesseract` (1D also suggests bypassing `< 50 char` scans to `NEUTRAL`). **1C** flags `PyMuPDF==2.2` as **AGPL-3.0** and specifies permissive `pypdfium2` + `pdfplumber` + `docling` + `rapidocr` + `tesseract` (`eng+hin`). | **Primary license/PyPI check wins (1C) + primary NSE XBRL circular (1B):** Use XBRL-first (`lxml`) + `pypdfium2` + `pdfplumber` + `docling` + selective `rapidocr`/`tesseract` (3-page cap on DSC-exempt veto scans; reject 1D's scan-bypass). | Resolved |
| 3 | **Primary local database (SQLite vs. Postgres 18)** | **1B/1D** store feeds, filings, dedup, scorecards, and LLM quota logs in **SQLite WAL**. **1C/1E** standardize on **PostgreSQL 18 + Valkey 8.1** and warn against SQLite substitution. | **Architecture unity (1C/1E):** Use PostgreSQL 18 as the single relational/vector/audit store and Valkey 8.1 + atomic JSON for hot reads; drop redundant SQLite filing/quota DBs (SQLite optional only inside `hishel`). | Resolved |
| 4 | **`pgvector` version, vector dim, HNSW & `tsvector`** | **1C** cites `pgvector==0.8.2` (Feb 2026), `halfvec(768)`, skip HNSW, `simple \|\| english` `tsvector`. **1E** cites `pgvector==0.8.7` (Oct 2026), placeholder `HALFVEC(384)`, default HNSW, `english`-only `tsvector`. | **Newer primary changelog (1E) + specialized retrieval design (1C):** Use `pgvector==0.8.7`, `HALFVEC(768)`, combined `simple \|\| english` `tsvector`, and composite B-tree without HNSW until cross-stock historical queries are needed. | Resolved |
| 5 | **Scorecard schema enums** | **1B/1D** use 6-class `catalyst_direction` + `event_risk_veto` + `fii_participant_regime` (`RISK_ON/NEUTRAL/RISK_OFF`). **1E** uses 4-class `regime` (`BULLISH/BEARISH/NEUTRAL/AVOID`) + `status` (`OK/DEGRADED_*`) + `completeness`. | **Merged:** Retain 1B/1D's 6-class `catalyst_direction` + `fii_participant_regime` + `event_risk_veto` alongside 1E's `status`, `completeness`, and `missing_inputs` in the unified DDL. | Resolved |
| 6 | **Cloudflare R2 free tier** | **1E** rejects R2 for PDF storage (requires card, bills overages automatically). **1F** adopts R2 (10 GB) for off-Oracle rolling daily `pg_dump` backups. | **Workload split:** Keep PDFs on local SSD (1E, zero overage risk); use R2 strictly for small 14–30 day rolling encrypted `pg_dump` backups (1F) or swap to Backblaze B2 (10 GB free) if avoiding auto-billed overages. | Resolved |
| 7 | **NSE cookie warm-up page** | **1B/1E** warm cookies on `https://www.nseindia.com` homepage. **1A** cites Nov 10, 2026 live testing showing homepage returns 403 while subpages return 200. | **Newer live-tested source wins (1A):** Warm cookies on `/companies-listing/corporate-filings-announcements` or `/market-data/pre-open-market-cm-and-emerge-market`. | Resolved |
| 8 | **Observability stack** | **1E** prefers local `prometheus-client` + `structlog` + optional local Prometheus (avoiding local Grafana stack RAM). **1F** recommends cloud **Grafana Cloud Free** + **Sentry Free** + **Healthchecks.io**. | **Complementary merge:** Emit `prometheus-client` + `structlog` locally (1E) and ship remotely to Grafana Cloud Free + Sentry + Healthchecks.io + Telegram (1F) with near-zero local RAM overhead. | Resolved |
| 9 | **Zerodha Kite Connect waiver & Dhan Data waiver** | **1A** (secondary, Nov 4, 2026) cites Zerodha waiver at ≥ **₹2,000/mo** brokerage (Oct 2026) and Dhan ₹499+GST waiver at ≥ 25 trades/30d. **1F** (primary Zerodha/Dhan docs) cites Zerodha rebate at ≥ **₹500/mo** brokerage and no Dhan waiver. | **Prefer primary docs (1F)**, but leave both waiver thresholds **OPEN** for direct broker confirmation if ever switching off ₹0 Upstox/Shoonya. (Also note Upstox ₹10 promo expiry conflict: Sep vs. Dec 31, 2026.) | Open (low impact under ₹0 Upstox/Shoonya) |
| 10 | **Intraday NSE polling vs. split-node IP rule** | **1D** schedules 60–90 s NSE JSON polling during 09:00–15:30 IST. **1A/1F** establish that OCI datacenter IPs get blocked by Akamai on `nseindia.com` and place scraping on the home PC. | **Architectural constraint:** Intraday NSE JSON polling must run on the home PC pushing updates to OCI Valkey; if the home PC is offline during market hours, fall back to `nsearchives` RSS on OCI or lock pre-market scorecards. | Open (developer ops choice) |
| 11 | **USD/INR exchange rate approximation** | **1D** uses verified Nov 28, 2026 FX rate **₹93.00/USD**; **1F** approximates AWS EIP $3.65/mo ≈ ₹310/mo (~₹85/USD; ₹339/mo at ₹93). | Use **₹93.00/USD** (primary Nov 28 feed in 1D) while noting both ranges in Section 3. | Resolved |

---

## 14. Open questions for the developer

**Live Smoke Tests & Verification Needed (UNVERIFIED Items):**

1. **Live NSE JSON schemas & direct CSV paths:** Run one `curl_cffi` home-broadband check at ~09:10 IST to verify exact Nov 2026 field names for `/api/market-data-pre-open?key=FO` and `/api/fiidiiTradeReact`, Akamai cookie TTL (`_abck`/`nsit`/`bm_sv`), and direct `nsearchives.nseindia.com` URLs for Short-Term ASM (`List_of_securities_shortlisted_under_ASM.csv`), price bands (`sec_list.csv`), and `corporates-corporateActions`.
2. **Broker choice & pre-open IEP check:** Choose between **Upstox** (cleanest SDK/WebSocket; verify whether ₹10 promo or ₹20/order applies), **Shoonya** (₹5/order), or **Flattrade** (verify equity intraday brokerage tariff). Test at 09:05–09:10 IST whether the chosen broker exposes live indicative IEP prior to 09:15 IST.
3. **OCI Mumbai provisioning & Reserved IP quota:** Attempt OCI signup (`ap-mumbai-1`) with an international card, confirm exact Reserved Public IPv4 quota on Free-only vs. PAYG in *Limits, Quotas and Usage*, and verify whether PAYG upgrade is acceptable to eliminate 7-day idle reclamation.
4. **Python 3.14 wheel & ARM64 check:** Run `uv add` early on Python 3.14 (and ARM64 for execution) to verify wheel availability for `rapidocr==3.10.0` (classifiers up to 3.13) and `ranx==0.3.21` (Numba; fall back to `ir-measures==0.4.3` if needed), and check `bm25s` license if adopted. Also verify whether `purgatory==3.0.2` accepts an injectable `Clock` (else use a 60-line Clock-native breaker).
5. **Hardware & LLM smoke benchmarks:**
   * Benchmark CPU throughput on 50 real NSE filings (≥ 10 scans, including Hindi/Devanagari) for `pdfplumber`, `rapidocr` vs. `tesseract`, `fastembed` (`bge-base-en-v1.5`), and Ollama `qwen3:4b`/`qwen3:8b` prompt-eval + generation latency.
   * Check your Google AI Studio dashboard for exact late-2026 free RPM/RPD on `gemini-3.5-flash-lite` / `gemini-3.8-flash`, and smoke-test Groq strict JSON Schema mode on `qwen/qwen3.8-27b` vs. `openai/gpt-oss-120b`.
6. **Empirical calibrations (₹0 offline scripts):**
   * Measure actual 30-day scanned-PDF %, NEAPS attachment size cap, and Hindi filing share across the ~200 F&O universe.
   * Backtest `fii_participant_regime` thresholds (`0.60/0.30`, `±25,000` contracts, `±₹2,500 Cr`) against 2023–2026 Nifty 50 OHLC before locking.
   * Measure FinBERT macro-F1 on the 250–300 audited NSE gold set before enabling Tier 1 auto-resolution, and calibrate intraday event-decay half-lives and observability alert thresholds after 20 trading days.
7. **Operational architecture decisions:**
   * Will your home PC stay awake during 09:15–15:30 IST to run Stage 5 intraday NSE announcement polling (pushing to OCI Valkey via WireGuard/Tailscale), or should Phase 1 run pre-market-only with OCI polling only `Online_announcements.xml` RSS?
   * Do you want Cloudflare R2 (requires card; auto-bills > 10 GB) or Backblaze B2 (verify cardless S3 Object Lock status if also used as secondary audit copy) for off-Oracle `pg_dump` backups?

---

## 15. Consolidated sources

*(187 sources were listed in the compiled report. They are summarised here by chunk. The full URL list is in the original paste and in the per-chunk reports, if saved.)*

- **1A (data acquisition):** PyPI pages for curl-cffi, nse, jugaad-data, nselib, nsepython; nsepython `rahu.py`; NSE Terms of Use (`nseindia.in/static/nse-terms-of-use`, 2025-10-29); NSE XBRL sample; `nsearchives` fo_secban; NSE ASM/GSM/ESM FAQs; BSE corp-filing attachments; Zerodha Kite Connect support; OpenAlgo state-of-algo-trading 2026; unofficed forum Akamai fix (Oct 2026); secondary blogs on FII/DII data and Akamai.
- **1B (filing semantics):** NSE surveillance circulars (SURV67801, ASM under IBC NSE/SURV/76349); NSE XBRL/NEAPS circulars (2023-01-27, 2025-04-02); NSE-IGIDR working papers; DSC guidance note; Zerodha and INDmoney notes on the Sep 2026 pre-open change; participant-OI explainers.
- **1C (document processing & retrieval):** PyPI and GitHub pages for pypdfium2, pdfplumber, docling, rapidocr, paddleocr, fastembed, bm25s, ranx, ir-measures; pgvector changelog; ParadeDB licence; FinMTEB (arXiv 2502.10990); PDF-extraction RAG benchmark (2026-02-11); tesseract release notes; model cards (bge-large, snowflake-arctic, ms-marco-MiniLM).
- **1D (LLM scoring):** Anthropic pricing, batch and structured-output docs; Groq rate limits and data policy; Gemini AI Studio rate-limits and structured-output docs; Ollama structured outputs; GitHub Models retirement; OpenRouter free models; FX feed (USD/INR 92.9955, 2026-11-28).
- **1E (pipeline engineering):** PyPI pages for aiolimiter, tenacity, purgatory, anyio, aiostream, pybreaker, aiobreaker, hishel, respx; Python 3.14 what's-new; PostgreSQL 18 notes; Cloudflare R2 and Backblaze pricing.
- **1F (zero-cost infra & brokers):** Oracle Cloud Always Free docs, pricing and retention-rule docs; AWS/GCP free-tier analyses; Indian ISP static-IP costs; Dhan, Zerodha, Upstox, Shoonya, Alice Blue, 5paisa pricing pages; Grafana, Sentry, Healthchecks/cron-monitoring comparisons; GitHub pricing; Bitwarden/Infisical secrets pricing; Angel One news on NSE static-IP limits (2026-11-25).
