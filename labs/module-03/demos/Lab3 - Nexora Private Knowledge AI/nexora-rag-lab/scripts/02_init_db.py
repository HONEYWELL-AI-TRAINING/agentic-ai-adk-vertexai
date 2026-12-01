"""Phases 3-4: check PostgreSQL and pgvector, then create the schema with the live embedding dimension."""
import _boot  # noqa: F401
import sys
from nexora_rag import config, db

cfg = config.load()
dim = cfg.require_dim()
try:
    with db.connect(cfg) as conn:
        print("PASS  connected:", conn.execute("SELECT version()").fetchone()[0].split(",")[0])
        db.init_schema(cfg, dim)
        v = conn.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()
        print("PASS  pgvector version:", v[0] if v else "NOT INSTALLED")
        got = db.schema_dimension(conn)
        print(f"{'PASS' if got == dim else 'FAIL'}  chunks.embedding = vector({got}); EMBED_DIM = {dim}")
        if got != dim:
            print("      Schema already exists with another size. Drop the tables or use a new database, then rerun.")
            sys.exit(1)
except Exception as e:
    print(f"FAIL  {type(e).__name__}: {e}")
    sys.exit(1)
