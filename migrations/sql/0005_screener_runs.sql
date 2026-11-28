-- 0005: Stage A/B results with per-symbol pass/fail reasons (Phase 2.3).
CREATE TABLE public.screener_runs (
    trade_date DATE        NOT NULL,
    stage      CHAR(1)     NOT NULL CHECK (stage IN ('A', 'B')),
    run_at     TIMESTAMPTZ NOT NULL,
    candidates JSONB       NOT NULL,  -- [{symbol, side, score, contributions, factors}]
    rejected   JSONB       NOT NULL,  -- {symbol: [reason, ...]}
    PRIMARY KEY (trade_date, stage)
);
GRANT SELECT, INSERT, UPDATE ON public.screener_runs TO tradeassist_app;
