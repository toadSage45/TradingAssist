-- 0004: copy of the research node's catalyst output on the execution node (Phase 1.6),
-- so the morning's inputs are auditable from the OLTP side even if Valkey is flushed.
CREATE TABLE public.catalyst_runs (
    trade_date DATE        NOT NULL,
    run_id     UUID        NOT NULL,
    manifest   JSONB       NOT NULL,
    stored_at  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (trade_date, run_id)
);
CREATE TABLE public.catalyst_scorecards (
    trade_date DATE        NOT NULL,
    symbol     VARCHAR(32) NOT NULL,
    run_id     UUID        NOT NULL,
    payload    JSONB       NOT NULL,
    stored_at  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (trade_date, symbol)
);
GRANT SELECT, INSERT, UPDATE ON public.catalyst_runs, public.catalyst_scorecards TO tradeassist_app;
