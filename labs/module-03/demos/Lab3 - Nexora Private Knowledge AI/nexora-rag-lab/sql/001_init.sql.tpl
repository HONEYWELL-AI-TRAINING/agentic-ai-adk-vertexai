-- Rendered by scripts/02_init_db.py. __DIM__ is replaced with EMBED_DIM from Phase 2.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
  id           bigserial PRIMARY KEY,
  filename     text        NOT NULL,
  sha256       text        NOT NULL UNIQUE,
  pages        int         NOT NULL DEFAULT 0,
  status       text        NOT NULL DEFAULT 'processing' CHECK (status IN ('processing','ready','failed')),
  error        text,
  ingested_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS chunks (
  id               bigserial PRIMARY KEY,
  document_id      bigint  NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  chunk_index      int     NOT NULL,
  page             int,
  content          text    NOT NULL,
  embedding        vector(__DIM__) NOT NULL,
  embedding_model  text    NOT NULL,
  UNIQUE (document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw ON chunks USING hnsw (embedding vector_cosine_ops);
