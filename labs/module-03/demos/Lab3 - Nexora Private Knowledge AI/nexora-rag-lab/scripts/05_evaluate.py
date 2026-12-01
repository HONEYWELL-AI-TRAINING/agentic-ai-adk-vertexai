"""Phase 13: run the evaluation set and print a scorecard. Exit code 1 if any scenario fails."""
import _boot  # noqa: F401
import sys
from nexora_rag import config, db, evaluate, rag, vertex

cfg = config.load(); cfg.require_dim()
client = vertex.VertexClient(cfg)
rows = []
with db.connect(cfg) as conn:
    for q in evaluate.load_questions():
        res = rag.run(q["question"], cfg.top_k, cfg, client.embed_query, lambda v, k: db.search(conn, v, k), client.chat)
        rows.append(evaluate.score_one(q, res))
for r in rows:
    flags = "".join("Y" if x else "." for x in (r.retrieved_expected, r.citations_ok, r.grounded, r.behaviour_ok))
    print(f"{'PASS' if r.passed else 'FAIL'}  {r.id:4} [{flags}] {r.latency_s:5.2f}s  {r.question[:70]}")
print("\nflags = retrieved / cited / grounded / behaviour")
print(evaluate.summarise(rows))
sys.exit(0 if all(r.passed for r in rows) else 1)
