-- 0003: exchange-feed ledger and collector health (Phase 1.2), legal names on instruments.
ALTER TABLE public.instruments ADD COLUMN legal_name TEXT;

CREATE TABLE public.rss_ledger (
    seq           BIGINT      GENERATED ALWAYS AS IDENTITY UNIQUE,
    dedup_key     CHAR(64)    PRIMARY KEY,
    source        VARCHAR(8)  NOT NULL,
    isin          CHAR(12),
    symbol        VARCHAR(32),
    company       TEXT        NOT NULL,
    bse_code      VARCHAR(8),
    subject       TEXT,
    description   TEXT        NOT NULL,
    link          TEXT        NOT NULL,
    published_at  TIMESTAMPTZ,
    meeting_date  DATE,
    purpose       TEXT,
    ex_date       DATE,
    series        VARCHAR(4),
    segment       TEXT,
    first_seen_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX idx_rss_ledger_seen ON public.rss_ledger (first_seen_at);
CREATE INDEX idx_rss_ledger_isin ON public.rss_ledger (isin, published_at DESC);

CREATE TABLE public.collector_polls (
    id             BIGINT      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source         VARCHAR(8)  NOT NULL,
    started_at     TIMESTAMPTZ NOT NULL,
    finished_at    TIMESTAMPTZ NOT NULL,
    ok             BOOLEAN     NOT NULL,
    http_status    INTEGER,
    items_total    INTEGER     NOT NULL DEFAULT 0,
    items_new      INTEGER     NOT NULL DEFAULT 0,
    oldest_item_at TIMESTAMPTZ,
    error          TEXT
);
CREATE INDEX idx_collector_polls_source ON public.collector_polls (source, started_at);

GRANT SELECT, INSERT ON public.rss_ledger, public.collector_polls TO tradeassist_app;
