-- The answer ledger: one row for every run that ends with an answer or an error, never changed afterwards
-- (m3-quality, design decision 8). It has no foreign keys: the next ingest replaces the index, so each row keeps
-- its own copy of the paths and lines it showed.

CREATE TABLE answers (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    trace_id text,  -- null when tracing is off
    repo_id bigint NOT NULL,
    revision text,
    question text NOT NULL,
    history_turns integer NOT NULL,
    rewritten text,
    mode text NOT NULL,
    outcome text NOT NULL,  -- as in the answer event, or 'error'
    stop_reason text,
    error text,  -- the error code of a failed run
    text text,
    citations jsonb NOT NULL,
    dropped jsonb NOT NULL,
    retrieved jsonb NOT NULL,
    tools jsonb NOT NULL,
    usage jsonb  -- null when no model was called
);

CREATE FUNCTION answers_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'the answer ledger is append-only: % is not allowed', TG_OP;
END
$$;

CREATE TRIGGER answers_no_change BEFORE UPDATE OR DELETE ON answers
    FOR EACH ROW EXECUTE FUNCTION answers_append_only();

CREATE TRIGGER answers_no_truncate BEFORE TRUNCATE ON answers
    FOR EACH STATEMENT EXECUTE FUNCTION answers_append_only();
