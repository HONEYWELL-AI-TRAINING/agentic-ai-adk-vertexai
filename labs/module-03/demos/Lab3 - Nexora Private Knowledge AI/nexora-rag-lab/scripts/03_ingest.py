"""Phases 5-8 from the command line: ingest every file in a folder (default data/nexora)."""
import _boot  # noqa: F401
import sys
from pathlib import Path
from nexora_rag import config, db, ingest, vertex

cfg = config.load(); cfg.require_dim()
folder = Path(sys.argv[1]) if len(sys.argv) > 1 else config.ROOT / "data" / "nexora"
files = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".pdf", ".txt", ".md"))
if not files:
    sys.exit(f"No PDF/TXT/MD files in {folder}")
client = vertex.VertexClient(cfg)
bad = 0
with db.connect(cfg) as conn:
    for p in files:
        r = ingest.ingest_file(conn, client, cfg, p.name, p.read_bytes())
        ms = " ".join(f"{k}={v:.0f}ms" for k, v in r.stage_ms.items())
        print(f"{r.status.upper():8} {p.name}  pages={r.pages} chunks={r.chunks}  {ms}  {r.error or ''}")
        bad += r.status == "failed"
    print("\n", db.stats(conn))
sys.exit(1 if bad else 0)
