-- The index of one repository: what was ingested, what was skipped and why, and the chunks retrieval serves.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE repos (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source text NOT NULL,
    provider text NOT NULL CHECK (provider IN ('github', 'local')),
    owner text,
    name text,
    revision text,  -- commit SHA for GitHub sources, content hash for local ones
    status text NOT NULL CHECK (status IN ('indexing', 'ready', 'failed')),
    phase text,
    error text,
    embedder text NOT NULL,
    dim integer NOT NULL,
    chunker_version text NOT NULL,
    counts jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);

-- At most one ingest runs at a time: the database itself refuses a second row in 'indexing'.
CREATE UNIQUE INDEX repos_one_indexing ON repos (status) WHERE status = 'indexing';

CREATE TABLE files (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repo_id bigint NOT NULL REFERENCES repos (id) ON DELETE CASCADE,
    path text NOT NULL,
    language text,
    content text NOT NULL,
    line_count integer NOT NULL,
    sha256 text NOT NULL,
    UNIQUE (repo_id, path)
);

CREATE TABLE skipped_files (
    repo_id bigint NOT NULL REFERENCES repos (id) ON DELETE CASCADE,
    path text NOT NULL,
    reason text NOT NULL,
    detail text,
    PRIMARY KEY (repo_id, path)
);

CREATE TABLE chunks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repo_id bigint NOT NULL REFERENCES repos (id) ON DELETE CASCADE,
    file_id bigint NOT NULL REFERENCES files (id) ON DELETE CASCADE,
    start_line integer NOT NULL,
    end_line integer NOT NULL CHECK (end_line >= start_line),
    symbol text,
    kind text NOT NULL,
    parent text,
    part integer,
    header text NOT NULL,
    text text NOT NULL,
    flags text[] NOT NULL DEFAULT '{}',
    search tsvector NOT NULL,
    -- No fixed dimension, so embedding models can be swapped; search is an exact scan at this scale.
    embedding vector NOT NULL
);

CREATE INDEX chunks_repo ON chunks (repo_id);
CREATE INDEX chunks_search ON chunks USING gin (search);
