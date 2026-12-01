"""PostgreSQL + pgvector access. Vectors travel as text literals, so no extra Python adapter is needed."""
from __future__ import annotations

from pathlib import Path

import psycopg

from .config import ROOT, Settings
from .models import Hit


def vec_literal(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.8g}" for x in v) + "]"


def connect(cfg: Settings) -> psycopg.Connection:
    return psycopg.connect(
        host=cfg.db_host, port=cfg.db_port, dbname=cfg.db_name, user=cfg.db_user, password=cfg.db_password, connect_timeout=5
    )


def init_schema(cfg: Settings, dim: int) -> None:
    sql = (ROOT / "sql" / "001_init.sql.tpl").read_text().replace("__DIM__", str(int(dim)))
    with connect(cfg) as conn:
        conn.execute(sql)


def schema_dimension(conn: psycopg.Connection) -> int | None:
    row = conn.execute(
        "SELECT a.atttypmod FROM pg_attribute a WHERE a.attrelid = to_regclass('chunks') "
        "AND a.attname = 'embedding' AND NOT a.attisdropped"
    ).fetchone()
    return row[0] if row else None


def stats(conn: psycopg.Connection) -> dict:
    docs = conn.execute("SELECT status, count(*) FROM documents GROUP BY status").fetchall()
    chunks = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    dims = conn.execute("SELECT vector_dims(embedding), count(*) FROM chunks GROUP BY 1").fetchall()
    return {"documents": dict(docs), "chunks": chunks, "vector_dims": dict(dims), "schema_dim": schema_dimension(conn)}


def list_documents(conn: psycopg.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT d.id, d.filename, d.pages, d.status, d.error, d.ingested_at, count(c.id) "
        "FROM documents d LEFT JOIN chunks c ON c.document_id = d.id GROUP BY d.id ORDER BY d.id"
    ).fetchall()
    keys = ("id", "filename", "pages", "status", "error", "ingested_at", "chunks")
    return [dict(zip(keys, r)) for r in rows]


def get_chunks(conn: psycopg.Connection, document_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT chunk_index, page, content FROM chunks WHERE document_id = %s ORDER BY chunk_index", (document_id,)
    ).fetchall()
    return [{"chunk_index": r[0], "page": r[1], "content": r[2]} for r in rows]


def find_document(conn: psycopg.Connection, sha256: str) -> tuple[int, str] | None:
    row = conn.execute("SELECT id, status FROM documents WHERE sha256 = %s", (sha256,)).fetchone()
    return (row[0], row[1]) if row else None


def create_document(conn: psycopg.Connection, filename: str, sha256: str, pages: int) -> int:
    doc_id = conn.execute(
        "INSERT INTO documents (filename, sha256, pages) VALUES (%s, %s, %s) RETURNING id", (filename, sha256, pages)
    ).fetchone()[0]
    conn.commit()
    return doc_id


def delete_document(conn: psycopg.Connection, document_id: int) -> None:
    conn.execute("DELETE FROM documents WHERE id = %s", (document_id,))
    conn.commit()


def add_chunks(conn: psycopg.Connection, document_id: int, rows: list[tuple[int, int | None, str, list[float]]], model: str) -> None:
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO chunks (document_id, chunk_index, page, content, embedding, embedding_model) "
            "VALUES (%s, %s, %s, %s, %s::vector, %s)",
            [(document_id, i, p, t, vec_literal(v), model) for i, p, t, v in rows],
        )
    conn.commit()


def set_status(conn: psycopg.Connection, document_id: int, status: str, error: str | None = None) -> None:
    conn.execute("UPDATE documents SET status = %s, error = %s WHERE id = %s", (status, error, document_id))
    conn.commit()


def search(conn: psycopg.Connection, query_vec: list[float], k: int) -> list[Hit]:
    rows = conn.execute(
        "SELECT c.id, d.filename, c.page, c.chunk_index, c.content, c.embedding <=> %s::vector AS distance "
        "FROM chunks c JOIN documents d ON d.id = c.document_id WHERE d.status = 'ready' "
        "ORDER BY distance LIMIT %s",
        (vec_literal(query_vec), k),
    ).fetchall()
    return [Hit(*r) for r in rows]
