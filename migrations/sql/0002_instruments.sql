-- 0002: canonical instrument master (Phase 0.7). Keyed by ISIN; one current row per ISIN.
CREATE TABLE public.instruments (
    isin                 CHAR(12)    PRIMARY KEY,
    symbol               VARCHAR(32) NOT NULL,
    name                 TEXT        NOT NULL,
    series               VARCHAR(4)  NOT NULL,
    tick_paise           INTEGER     NOT NULL CHECK (tick_paise > 0),
    is_fo_underlying     BOOLEAN     NOT NULL,
    is_cas_eligible      BOOLEAN     NOT NULL,
    trade_active         BOOLEAN     NOT NULL,
    fo_lot_size          INTEGER,
    upper_circuit_paise  BIGINT,
    lower_circuit_paise  BIGINT,
    price_band_pct       SMALLINT,
    surveillance         TEXT,
    broker_tokens        JSONB       NOT NULL,
    master_date          DATE        NOT NULL
);
CREATE INDEX idx_instruments_symbol ON public.instruments (symbol);

CREATE TABLE public.instrument_symbol_history (
    isin        CHAR(12)    NOT NULL,
    symbol      VARCHAR(32) NOT NULL,
    valid_from  DATE        NOT NULL,
    valid_to    DATE,
    PRIMARY KEY (isin, valid_from)
);

CREATE TABLE public.instrument_master_runs (
    trading_date DATE        PRIMARY KEY,
    status       VARCHAR(16) NOT NULL CHECK (status IN ('APPLIED', 'REJECTED')),
    eq_count     INTEGER     NOT NULL,
    warnings     JSONB       NOT NULL,
    diff         JSONB       NOT NULL,
    detail       TEXT        NOT NULL DEFAULT '',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.instruments, public.instrument_symbol_history,
    public.instrument_master_runs TO tradeassist_app;
