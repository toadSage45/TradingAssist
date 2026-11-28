-- 0001: runtime role, tamper-evident audit log, system_state (halt latch layer 1).
-- Run as the schema owner (tradeassist_admin). Plan Phase 0.8 / 0.10.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tradeassist_app') THEN
        CREATE ROLE tradeassist_app NOLOGIN;  -- login users are granted this role by ops
    END IF;
END
$$;

CREATE SCHEMA IF NOT EXISTS audit;
REVOKE ALL ON SCHEMA audit FROM PUBLIC;

CREATE TABLE audit.event_log (
    seq_id            BIGINT GENERATED ALWAYS AS IDENTITY,
    occurred_at_utc   TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    engine_ts_ns      BIGINT      NOT NULL,
    trading_date_ist  DATE        NOT NULL,
    correlation_id    UUID        NOT NULL,
    event_type        VARCHAR(64)  NOT NULL,
    entity_type       VARCHAR(32)  NOT NULL,
    entity_id         VARCHAR(128) NOT NULL,
    canonical_payload TEXT        NOT NULL,   -- orjson OPT_SORT_KEYS; hashed verbatim
    prev_hash         CHAR(64)    NOT NULL,
    row_hash          CHAR(64)    NOT NULL,
    PRIMARY KEY (trading_date_ist, seq_id)
) PARTITION BY RANGE (trading_date_ist);

CREATE INDEX idx_audit_corr ON audit.event_log (correlation_id);
CREATE INDEX idx_audit_entity ON audit.event_log (entity_type, entity_id, seq_id);
CREATE INDEX idx_audit_seq ON audit.event_log (seq_id);

CREATE TABLE audit.chain_head (
    chain_id    SMALLINT PRIMARY KEY CHECK (chain_id = 1),
    last_seq_id BIGINT   NOT NULL,
    last_hash   CHAR(64) NOT NULL
);
INSERT INTO audit.chain_head VALUES (1, 0, repeat('0', 64));

-- Monthly partitions are created ahead of time by this admin-only function.
CREATE FUNCTION audit.ensure_month_partition(month_start DATE) RETURNS VOID
LANGUAGE plpgsql AS $$
DECLARE
    first_day DATE := date_trunc('month', month_start)::date;
    name TEXT := format('event_log_p%s', to_char(first_day, 'YYYY_MM'));
BEGIN
    EXECUTE format(
        'CREATE TABLE IF NOT EXISTS audit.%I PARTITION OF audit.event_log '
        'FOR VALUES FROM (%L) TO (%L)',
        name, first_day, (first_day + INTERVAL '1 month')::date
    );
END
$$;
REVOKE ALL ON FUNCTION audit.ensure_month_partition(DATE) FROM PUBLIC;

SELECT audit.ensure_month_partition(d::date)
FROM generate_series(DATE '2026-11-01', DATE '2027-12-01', INTERVAL '1 month') AS d;

CREATE FUNCTION audit.fn_chain() RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, audit AS $$
DECLARE
    v_prev CHAR(64);
BEGIN
    PERFORM pg_advisory_xact_lock(hashtext('tradeassist_audit_chain_v1'));
    SELECT last_hash INTO v_prev FROM audit.chain_head WHERE chain_id = 1 FOR UPDATE;
    NEW.prev_hash := v_prev;
    NEW.row_hash := encode(sha256(convert_to(concat_ws('|',
        NEW.prev_hash,
        NEW.seq_id::text,
        to_char(NEW.occurred_at_utc AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
        NEW.engine_ts_ns::text,
        NEW.trading_date_ist::text,
        NEW.correlation_id::text,
        NEW.event_type,
        NEW.entity_type,
        NEW.entity_id,
        NEW.canonical_payload
    ), 'UTF8')), 'hex');
    UPDATE audit.chain_head SET last_seq_id = NEW.seq_id, last_hash = NEW.row_hash
    WHERE chain_id = 1;
    RETURN NEW;
END
$$;

CREATE FUNCTION audit.fn_forbid_mutation() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit.event_log is append-only; % is not allowed', TG_OP
        USING ERRCODE = 'insufficient_privilege';
END
$$;

CREATE TRIGGER trg_audit_chain BEFORE INSERT ON audit.event_log
    FOR EACH ROW EXECUTE FUNCTION audit.fn_chain();
CREATE TRIGGER trg_audit_immutable BEFORE UPDATE OR DELETE ON audit.event_log
    FOR EACH ROW EXECUTE FUNCTION audit.fn_forbid_mutation();

GRANT USAGE ON SCHEMA audit TO tradeassist_app;
GRANT INSERT, SELECT ON audit.event_log TO tradeassist_app;
-- tradeassist_app has no privileges on audit.chain_head (only the SECURITY DEFINER trigger).

CREATE TABLE public.system_state (
    key        VARCHAR(64) PRIMARY KEY,
    value      JSONB       NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
GRANT SELECT, INSERT, UPDATE ON public.system_state TO tradeassist_app;
