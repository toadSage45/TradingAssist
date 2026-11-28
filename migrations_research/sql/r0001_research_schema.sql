-- r0001: research-node schema (Phase 1.3/1.6; R1 §9). Postgres 18 + pgvector.
CREATE EXTENSION IF NOT EXISTS vector;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tradeassist_research') THEN
        CREATE ROLE tradeassist_research LOGIN;
    END IF;
END $$;

CREATE TABLE attachments (
    sha256        CHAR(64)    PRIMARY KEY,
    local_path    TEXT        NOT NULL,
    mime_type     TEXT        NOT NULL DEFAULT 'application/pdf',
    size_bytes    INTEGER     NOT NULL CHECK (size_bytes >= 0),
    source_url    TEXT        NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE announcements (
    dedup_key         CHAR(64)    PRIMARY KEY,  -- rss_ledger.dedup_key
    source            VARCHAR(8)  NOT NULL,
    symbol            VARCHAR(32) NOT NULL,
    isin              CHAR(12)    NOT NULL,
    published_at      TIMESTAMPTZ NOT NULL,
    subject           TEXT,
    description       TEXT        NOT NULL,
    link              TEXT        NOT NULL,
    tier0_category    TEXT        NOT NULL,
    tier0_action      TEXT        NOT NULL,
    tier0_veto_reason TEXT,
    attachment_sha256 CHAR(64)    REFERENCES attachments (sha256),
    ingested_at       TIMESTAMPTZ NOT NULL
);
CREATE INDEX idx_ann_symbol_pub ON announcements (symbol, published_at DESC);

CREATE TABLE extracted_texts (
    attachment_sha256 CHAR(64)    REFERENCES attachments (sha256) ON DELETE CASCADE,
    extractor_version TEXT        NOT NULL,
    page_count        SMALLINT    NOT NULL,
    char_count        INTEGER     NOT NULL,
    ocr_used          BOOLEAN     NOT NULL DEFAULT FALSE,
    text_body         TEXT        NOT NULL,
    status            TEXT        NOT NULL
        CHECK (status IN ('OK', 'EMPTY_OCR_NEEDED', 'FAILED', 'SKIPPED_TOO_LARGE')),
    extracted_at      TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (attachment_sha256, extractor_version)
);

CREATE TABLE document_chunks (
    id                UUID        PRIMARY KEY DEFAULT uuidv7(),
    attachment_sha256 CHAR(64)    NOT NULL REFERENCES attachments (sha256) ON DELETE CASCADE,
    symbol            VARCHAR(32) NOT NULL,
    published_at      TIMESTAMPTZ NOT NULL,
    filing_category   TEXT,
    page_start        SMALLINT,
    page_end          SMALLINT,
    section_title     TEXT,
    is_table          BOOLEAN     NOT NULL DEFAULT FALSE,
    ocr_used          BOOLEAN     NOT NULL DEFAULT FALSE,
    token_count       INTEGER     NOT NULL DEFAULT 0,
    chunker_version   TEXT        NOT NULL,
    chunk_idx         INTEGER     NOT NULL,
    content           TEXT        NOT NULL,
    embedding         HALFVEC(768) NOT NULL,
    tsv               TSVECTOR GENERATED ALWAYS AS (
                          to_tsvector('simple', content) || to_tsvector('english', content)
                      ) STORED,
    UNIQUE (attachment_sha256, chunker_version, chunk_idx)
);
-- Filtered exact search (symbol + 36 h leaves 10-60 rows): no HNSW on the intraday path.
CREATE INDEX idx_chunks_sym ON document_chunks (symbol, published_at DESC);
CREATE INDEX idx_chunks_tsv ON document_chunks USING gin (tsv);

CREATE TABLE catalyst_scorecards (
    trade_date             DATE        NOT NULL,
    symbol                 VARCHAR(32) NOT NULL,
    catalyst_direction     TEXT        NOT NULL CHECK (catalyst_direction IN (
        'STRONG_BULLISH', 'MILD_BULLISH', 'NEUTRAL', 'MILD_BEARISH', 'STRONG_BEARISH',
        'TOXIC_NO_TRADE')),
    catalyst_confidence    NUMERIC(4, 3) NOT NULL CHECK (catalyst_confidence BETWEEN 0 AND 1),
    event_risk_veto        BOOLEAN     NOT NULL,
    fii_participant_regime TEXT        NOT NULL CHECK (fii_participant_regime IN ('RISK_ON', 'NEUTRAL', 'RISK_OFF')),
    status                 TEXT        NOT NULL CHECK (status IN ('OK', 'DEGRADED_RULE_ONLY', 'DEGRADED_NEUTRAL')),
    completeness           NUMERIC(4, 3) NOT NULL CHECK (completeness BETWEEN 0 AND 1),
    data_freshness_ok      BOOLEAN     NOT NULL,
    score_source           TEXT        NOT NULL CHECK (score_source IN ('DETERMINISTIC', 'LLM_VERIFIED', 'FALLBACK_NEUTRAL')),
    payload                JSONB       NOT NULL,
    run_id                 UUID        NOT NULL,
    updated_at             TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (trade_date, symbol)
);

CREATE TABLE llm_call_logs (
    id            UUID        PRIMARY KEY DEFAULT uuidv7(),
    run_id        UUID        NOT NULL,
    trade_date    DATE        NOT NULL,
    symbol        VARCHAR(32),
    provider      TEXT        NOT NULL,
    model         TEXT        NOT NULL,
    prompt_sha256 CHAR(64)    NOT NULL,
    input_tokens  INTEGER     NOT NULL DEFAULT 0,
    output_tokens INTEGER     NOT NULL DEFAULT 0,
    latency_ms    INTEGER     NOT NULL,
    used_fallback BOOLEAN     NOT NULL DEFAULT FALSE,
    est_cost_usd  NUMERIC(10, 6) NOT NULL DEFAULT 0 CHECK (est_cost_usd = 0),  -- zero budget
    error_code    TEXT,
    created_at    TIMESTAMPTZ NOT NULL
);
CREATE INDEX idx_llm_logs_date ON llm_call_logs (trade_date, provider);

CREATE TABLE preopen_snapshots (
    trade_date      DATE        NOT NULL,
    symbol          VARCHAR(32) NOT NULL,
    iep_paise       BIGINT,
    prev_close_paise BIGINT,
    total_buy_qty   BIGINT,
    total_sell_qty  BIGINT,
    final_quantity  BIGINT,
    gap_pct         DOUBLE PRECISION,
    imbalance_ratio DOUBLE PRECISION,
    captured_at     TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (trade_date, symbol)
);

-- Stage 0 caches (participant OI, FII/DII cash, ban list) keyed by trade date.
CREATE TABLE participant_oi_daily (
    trade_date   DATE   PRIMARY KEY,
    fii_long     BIGINT NOT NULL,
    fii_short    BIGINT NOT NULL,
    client_long  BIGINT NOT NULL,
    client_short BIGINT NOT NULL
);
CREATE TABLE fii_dii_cash_daily (
    trade_date DATE             PRIMARY KEY,
    fii_net_cr DOUBLE PRECISION NOT NULL,
    dii_net_cr DOUBLE PRECISION NOT NULL
);

GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO tradeassist_research;
