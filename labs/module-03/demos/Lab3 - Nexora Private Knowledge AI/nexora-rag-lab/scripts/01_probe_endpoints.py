"""Phase 2: call both endpoints once, show the raw response shape, and report the REAL embedding dimension."""
import _boot  # noqa: F401
import json, sys, time
from nexora_rag import config, vertex

cfg = config.load(); cfg.require_cloud()
client = vertex.VertexClient(cfg)
failed = False

print("== CHAT ==")
try:
    t = time.perf_counter()
    text = client.chat("Reply with the single word: ready")
    print(f"PASS  {time.perf_counter()-t:.2f}s  reply: {text[:120]!r}")
except Exception as e:
    failed = True
    print(f"FAIL  {type(e).__name__}: {e}\n      Check CHAT_ENDPOINT_ID, CHAT_INSTANCE_JSON against the endpoint's sample request, and your login.")

print("\n== EMBEDDING ==")
try:
    probe_cfg = cfg.__class__(**{**cfg.__dict__, "embed_dim": None})   # do not validate against EMBED_DIM yet
    probe = vertex.VertexClient(probe_cfg)
    q = probe.embed([vertex.format_query("object storage error rate", cfg.use_task_prefix)])[0]
    d = probe.embed([vertex.format_document("Escalate to the storage on-call lead.", "probe", cfg.use_task_prefix)])[0]
    print(f"PASS  query vector length    = {len(q)}")
    print(f"PASS  document vector length = {len(d)}")
    if len(q) != len(d):
        failed = True; print("FAIL  query and document lengths differ. Fix the input contract before continuing.")
    else:
        print(f"\nPut this in .env:   EMBED_DIM={len(q)}")
        if cfg.embed_dim and cfg.embed_dim != len(q):
            failed = True; print(f"FAIL  .env says EMBED_DIM={cfg.embed_dim} but the endpoint returns {len(q)}")
except Exception as e:
    failed = True
    print(f"FAIL  {type(e).__name__}: {e}\n      Check EMBED_ENDPOINT_ID and EMBED_INSTANCE_JSON against the endpoint's sample request.")
sys.exit(1 if failed else 0)
