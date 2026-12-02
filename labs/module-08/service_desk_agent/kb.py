# service_desk_agent/kb.py: the pre-built knowledge base (Module 3 guide §3)
"""Schema, chunking, embeddings, hybrid search with Reciprocal Rank Fusion, and re-ranking.

Two back ends, one interface:

* ``KB_DSN`` set: PostgreSQL with pgvector, loaded once by ``load_kb.py`` (the trainer's
  shared instance, or your own container). Hybrid search is one SQL round trip.
* ``KB_DSN`` empty: an in-memory copy built from ``data/kb_corpus.jsonl`` on first use. The
  same chunks, the same Reciprocal Rank Fusion, with full-text search approximated in Python.

Embeddings come from ``EMBED_MODEL`` (for example ``gemini-embedding-001``). Offline
(``AGENT_MODEL=offline-*``, or ``EMBED_MODEL`` empty or ``offline-*``) they come from a
hashing stand-in; see ``_offline_rag.py``.
"""

from __future__ import annotations

import json
import math
import os
from datetime import date, datetime
from functools import cache

from . import _offline_rag
from .tools import _find_data_dir

EMBED_DIM = 768            # gemini-embedding-001 truncated to 768 (Matryoshka); keep it below HNSW's 2,000 limit
MAX_CHUNK_CHARS = 1200

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS kb_chunks (
    id         bigserial PRIMARY KEY,
    doc_id     text NOT NULL,        -- KB-0207, PM-1964, POL-004, RB:payments-api#cache-warm-up
    source     text NOT NULL CHECK (source IN ('kb', 'runbook', 'postmortem', 'policy')),
    service    text NOT NULL,        -- a catalogue service, or 'all'
    title      text NOT NULL,
    body       text NOT NULL,
    updated_at date NOT NULL,
    embedding  vector({EMBED_DIM}) NOT NULL,
    tsv        tsvector GENERATED ALWAYS AS (to_tsvector('english', title || ' ' || body)) STORED
);
CREATE INDEX IF NOT EXISTS kb_chunks_embedding ON kb_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS kb_chunks_tsv ON kb_chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS kb_chunks_filter ON kb_chunks (service, source);

CREATE TABLE IF NOT EXISTS change_records (   -- ticket data: filtered, not embedded
    id         text PRIMARY KEY,     -- DEP-8812 (release) or CR-3309 (change request)
    service    text NOT NULL,        -- the component that changed
    title      text NOT NULL,
    status     text NOT NULL,        -- completed, stalled ..., waiting for CAB approval
    started_at timestamptz NOT NULL,
    ended_at   timestamptz
);
CREATE INDEX IF NOT EXISTS change_records_started ON change_records (started_at);

CREATE TABLE IF NOT EXISTS kb_meta (key text PRIMARY KEY, value text NOT NULL);
"""


# --------------------------------------------------------------------------- embeddings


def embed_model() -> str:
    """The embedding model in use: EMBED_MODEL, or the offline stand-in when the lab runs offline."""
    model = os.environ.get("EMBED_MODEL", "")
    if not model or model.startswith("offline-") or os.environ.get("AGENT_MODEL", "").startswith("offline-"):
        return _offline_rag.EMBED_MODEL
    return model


@cache
def _client():
    from google import genai

    return genai.Client()     # project, location and Vertex AI mode come from .env (Module 1 §3.2)


async def embed(texts: list[str], task_type: str) -> list[list[float]]:
    """RETRIEVAL_DOCUMENT when you index, RETRIEVAL_QUERY when you search."""
    if embed_model() == _offline_rag.EMBED_MODEL:
        return [_offline_rag.embed(text, EMBED_DIM) for text in texts]
    from google.genai import types

    vectors = []
    for text in texts:        # gemini-embedding-001 takes one input text per request
        response = await _client().aio.models.embed_content(
            model=embed_model(), contents=text,
            config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=EMBED_DIM),
        )
        vectors.append(response.embeddings[0].values)
    return vectors


# --------------------------------------------------------------------------- corpus and chunking


def load_corpus() -> list[dict]:
    """The 18 source documents: runbook sections, KB articles, postmortems and policies."""
    path = _find_data_dir() / "kb_corpus.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_changes() -> list[dict]:
    """The change records (DEP- releases and CR- change requests), with timezone-aware times."""
    rows = json.loads((_find_data_dir() / "change_records.json").read_text(encoding="utf-8"))
    for row in rows:
        for key in ("started_at", "ended_at"):
            row[key] = datetime.fromisoformat(row[key]) if row[key] else None
    return rows


def chunk(doc: dict) -> list[str]:
    """Split on blank lines into chunks of about MAX_CHUNK_CHARS, each prefixed with the document title."""
    chunks, current = [], ""
    for para in doc["body"].split("\n\n"):
        if current and len(current) + len(para) > MAX_CHUNK_CHARS:
            chunks.append(current.strip())
            current = ""
        current += para + "\n\n"
    if current.strip():
        chunks.append(current.strip())
    return [f"{doc['title']}\n{c}" for c in chunks]     # the header keeps each chunk self-describing


# --------------------------------------------------------------------------- PostgreSQL + pgvector


def using_postgres() -> bool:
    return bool(os.environ.get("KB_DSN"))


async def connect():
    """An autocommit connection to the knowledge base, with the vector type registered."""
    import psycopg
    from pgvector.psycopg import register_vector_async
    from psycopg.rows import dict_row

    conn = await psycopg.AsyncConnection.connect(os.environ["KB_DSN"], autocommit=True, row_factory=dict_row)
    await register_vector_async(conn)
    return conn


HYBRID_SQL = """
WITH terms AS (    -- plainto_tsquery ANDs every word; a question needs ANY of them to match
    SELECT replace(plainto_tsquery('english', %(query)s)::text, ' & ', ' | ')::tsquery AS q
),
semantic AS (
    SELECT id, RANK() OVER (ORDER BY embedding <=> %(qvec)s) AS rank
    FROM kb_chunks
    WHERE (%(service)s = '' OR service IN (%(service)s, 'all'))
      AND (%(source)s = 'any' OR source = %(source)s)
    ORDER BY embedding <=> %(qvec)s
    LIMIT %(candidates)s
),
keyword AS (
    SELECT id, RANK() OVER (ORDER BY ts_rank_cd(tsv, q) DESC) AS rank
    FROM kb_chunks, terms
    WHERE tsv @@ q
      AND (%(service)s = '' OR service IN (%(service)s, 'all'))
      AND (%(source)s = 'any' OR source = %(source)s)
    ORDER BY ts_rank_cd(tsv, q) DESC
    LIMIT %(candidates)s
)
SELECT c.doc_id, c.source, c.service, c.title, c.body, c.updated_at,
       COALESCE(%(w_vec)s::float / (%(rrf_k)s + s.rank), 0.0)    -- ::float: an int weight would
     + COALESCE(%(w_kw)s::float / (%(rrf_k)s + k.rank), 0.0) AS rrf  -- make integer division return 0
FROM semantic s
FULL OUTER JOIN keyword k USING (id)
JOIN kb_chunks c ON c.id = COALESCE(s.id, k.id)
ORDER BY rrf DESC
LIMIT %(candidates)s
"""


async def _check_model(conn) -> None:
    row = await (await conn.execute("SELECT value FROM kb_meta WHERE key = 'embed_model'")).fetchone()
    if row and row["value"] != embed_model():
        raise RuntimeError(f"The knowledge base at KB_DSN was embedded with {row['value']}, but this run embeds "
                           f"queries with {embed_model()}. Rebuild it with load_kb.py, or set EMBED_MODEL to match.")


async def _postgres_search(query: str, qvec: list[float], params: dict) -> list[dict]:
    from pgvector import Vector

    async with await connect() as conn:
        await _check_model(conn)
        await conn.execute("SET hnsw.iterative_scan = relaxed_order")   # keep scanning when filters drop rows
        return await (await conn.execute(HYBRID_SQL, params | {"qvec": Vector(qvec), "query": query})).fetchall()


# --------------------------------------------------------------------------- in-memory back end


class MemoryKB:
    """The same chunks and fusion as the SQL, in Python. Built once per process."""

    def __init__(self, rows: list[dict]):
        self.rows = rows                                  # each row: doc_id, ..., embedding, terms
        self.changes = load_changes()

    @classmethod
    async def build(cls) -> MemoryKB:
        rows = []
        for doc in load_corpus():
            for text in chunk(doc):
                rows.append({"id": len(rows) + 1, "doc_id": doc["doc_id"], "source": doc["source"],
                             "service": doc["service"], "title": doc["title"], "body": text,
                             "updated_at": date.fromisoformat(doc["updated_at"]),
                             "terms": _offline_rag.ts_terms(doc["title"] + " " + text)})
        vectors = await _cached_embeddings([r["body"] for r in rows])
        for row, vector in zip(rows, vectors):
            row["embedding"] = vector
        return cls(rows)

    def search(self, qvec: list[float], query: str, p: dict) -> list[dict]:
        pool = [r for r in self.rows
                if (p["service"] == "" or r["service"] in (p["service"], "all"))
                and (p["source"] == "any" or r["source"] == p["source"])]
        semantic = _rank([(r["id"], _cosine_distance(qvec, r["embedding"])) for r in pool], p["candidates"])
        q_terms = _offline_rag.ts_terms(query)
        scored = [(r["id"], -_offline_rag.ts_rank(r["terms"], q_terms)) for r in pool if q_terms & r["terms"].keys()]
        keyword = _rank(scored, p["candidates"])
        ids = set(semantic) | set(keyword)
        by_id = {r["id"]: r for r in pool}
        fused = []
        for i in ids:
            rrf = (p["w_vec"] / (p["rrf_k"] + semantic[i]) if i in semantic else 0.0) \
                + (p["w_kw"] / (p["rrf_k"] + keyword[i]) if i in keyword else 0.0)
            row = by_id[i]
            fused.append({k: row[k] for k in ("doc_id", "source", "service", "title", "body", "updated_at")}
                         | {"rrf": rrf, "_id": i})
        fused.sort(key=lambda r: (-r["rrf"], r["_id"]))
        return [{k: v for k, v in r.items() if k != "_id"} for r in fused[: p["candidates"]]]


def _rank(scored: list[tuple[int, float]], limit: int) -> dict[int, int]:
    """SQL RANK(): ascending by score, ties share a rank, then LIMIT."""
    scored = sorted(scored, key=lambda pair: (pair[1], pair[0]))[:limit]
    ranks, previous, rank = {}, None, 0
    for position, (i, score) in enumerate(scored, start=1):
        if score != previous:
            rank, previous = position, score
        ranks[i] = rank
    return ranks


def _cosine_distance(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return 1.0 - dot / norm if norm else 1.0


async def _cached_embeddings(texts: list[str]) -> list[list[float]]:
    """Offline: compute. Gemini: reuse outputs/kb_embeddings_<model>.json so the corpus is embedded once."""
    if embed_model() == _offline_rag.EMBED_MODEL:
        return await embed(texts, "RETRIEVAL_DOCUMENT")
    path = _find_data_dir().parent / "outputs" / f"kb_embeddings_{embed_model()}.json"
    cached = json.loads(path.read_text()) if path.is_file() else {}
    missing = [t for t in texts if t not in cached]
    for text, vector in zip(missing, await embed(missing, "RETRIEVAL_DOCUMENT")):
        cached[text] = vector
    if missing:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(cached))
    return [cached[t] for t in texts]


_memory: MemoryKB | None = None


async def memory_kb() -> MemoryKB:
    global _memory
    if _memory is None:
        _memory = await MemoryKB.build()
    return _memory


def reset() -> None:
    """Forget the in-memory copy (after you change the corpus, chunking or EMBED_MODEL)."""
    global _memory
    _memory = None


# --------------------------------------------------------------------------- hybrid search


async def hybrid_search(query: str, *, service: str = "", source: str = "any", top: int = 4,
                        w_vec: float = 1.0, w_kw: float = 1.0, candidates: int = 20, rrf_k: int = 60,
                        rerank_top: int = 0) -> list[dict]:
    """Best chunk per document, ranked by RRF (and by the re-ranker when rerank_top > 0)."""
    [qvec] = await embed([query], "RETRIEVAL_QUERY")
    params = dict(service=service, source=source, candidates=candidates, w_vec=w_vec, w_kw=w_kw, rrf_k=rrf_k)
    if using_postgres():
        rows = await _postgres_search(query, qvec, params)
    else:
        rows = (await memory_kb()).search(qvec, query, params)
    best: dict[str, dict] = {}
    for row in rows:                                     # rows arrive best first
        best.setdefault(row["doc_id"], row)
    ranked = list(best.values())
    if rerank_top:
        ranked = await rerank(query, ranked[:rerank_top])
    return ranked[:top]


async def keyword_matches(query: str, *, or_terms: bool = True) -> int:
    """How many chunks match the query in full-text search: OR of the words, or plainto_tsquery's AND."""
    if using_postgres():
        sql = ("SELECT count(*) AS n FROM kb_chunks WHERE tsv @@ "
               + ("replace(plainto_tsquery('english', %(q)s)::text, ' & ', ' | ')::tsquery" if or_terms
                  else "plainto_tsquery('english', %(q)s)"))
        async with await connect() as conn:
            return (await (await conn.execute(sql, {"q": query})).fetchone())["n"]
    terms = set(_offline_rag.ts_terms(query))
    rows = (await memory_kb()).rows
    if not terms:
        return 0
    test = (lambda r: terms & r["terms"].keys()) if or_terms else (lambda r: terms <= r["terms"].keys())
    return sum(1 for r in rows if test(r))


async def chunk_count() -> tuple[int, int]:
    """(documents, chunks) in the knowledge base."""
    if using_postgres():
        async with await connect() as conn:
            row = await (await conn.execute("SELECT count(DISTINCT doc_id) AS d, count(*) AS c FROM kb_chunks")).fetchone()
            return row["d"], row["c"]
    rows = (await memory_kb()).rows
    return len({r["doc_id"] for r in rows}), len(rows)


# --------------------------------------------------------------------------- re-ranking


async def rerank(query: str, rows: list[dict]) -> list[dict]:
    """Re-score candidates with the ranking API; a no-op when RANKER_MODEL is unset."""
    model = os.environ.get("RANKER_MODEL")
    if not model:
        return rows
    if model.startswith("offline-") or os.environ.get("AGENT_MODEL", "").startswith("offline-"):
        return _offline_rag.rerank(query, rows)
    from google.cloud import discoveryengine_v1 as discoveryengine

    client = discoveryengine.RankServiceAsyncClient()
    request = discoveryengine.RankRequest(
        ranking_config=client.ranking_config_path(
            project=os.environ["GOOGLE_CLOUD_PROJECT"], location="global",
            ranking_config="default_ranking_config"),
        model=model, query=query, top_n=len(rows),
        records=[discoveryengine.RankingRecord(id=str(i), title=r["title"], content=r["body"])
                 for i, r in enumerate(rows)],
    )
    response = await client.rank(request=request)
    return [rows[int(rec.id)] | {"rerank_score": rec.score} for rec in response.records]


# --------------------------------------------------------------------------- parent documents (§7.2)

PARENT_SQL = """
SELECT doc_id, min(title) AS title, string_agg(body, E'\\n\\n' ORDER BY id) AS body
FROM kb_chunks
WHERE doc_id = ANY(%(ids)s)            -- doc_ids from hybrid_search
GROUP BY doc_id
"""


async def parent_documents(ids: list[str]) -> list[dict]:
    """The matched chunks' parents, reassembled in order (one row per document)."""
    if using_postgres():
        async with await connect() as conn:
            rows = await (await conn.execute(PARENT_SQL, {"ids": ids})).fetchall()
    else:
        rows = []
        for doc_id in ids:
            parts = [r for r in (await memory_kb()).rows if r["doc_id"] == doc_id]
            if parts:
                rows.append({"doc_id": doc_id, "title": parts[0]["title"],
                             "body": "\n\n".join(p["body"] for p in parts)})
    order = {doc_id: i for i, doc_id in enumerate(ids)}
    return sorted(rows, key=lambda r: order[r["doc_id"]])
