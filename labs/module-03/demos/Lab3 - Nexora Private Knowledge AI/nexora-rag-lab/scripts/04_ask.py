"""Phases 9-12 from the command line: ask one question and print the trace, answer and citations."""
import _boot  # noqa: F401
import sys
from nexora_rag import config, db, rag, vertex

cfg = config.load(); cfg.require_dim()
q = " ".join(sys.argv[1:]) or "What is the acknowledgement target for a P1 incident?"
client = vertex.VertexClient(cfg)
with db.connect(cfg) as conn:
    res = rag.run(q, cfg.top_k, cfg, client.embed_query, lambda v, k: db.search(conn, v, k), client.chat)
for s in res.steps:
    print(f"{s.status.upper():8} {s.name:36} {s.ms:7.0f} ms  {s.detail}")
print("\nANSWER:", res.answer)
for c in res.citations:
    print(f"  [{c.tag}] {c.filename} p.{c.page} (chunk {c.chunk_id})")
for i, h in enumerate(res.hits, 1):
    print(f"  S{i} distance={h.distance:.3f} {h.filename} p.{h.page}")
