"""Nexora RAG Console. Run:  streamlit run app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import pandas as pd
import streamlit as st

from nexora_rag import config, db, evaluate, ingest, rag, vertex

st.set_page_config(page_title="Nexora RAG Console", page_icon=None, layout="wide")
st.markdown(
    """<style>
    .block-container{padding-top:1.4rem;max-width:1150px}
    .chip{display:inline-block;padding:2px 10px;border-radius:999px;font:600 12px monospace;margin-right:6px}
    .ok{background:#E4F5EC;color:#1E8E5A}.bad{background:#FCEBE9;color:#C0392B}.warn{background:#FBF3E4;color:#B7791F}.skip{background:#EEF2F5;color:#566B7C}
    .step{border-left:4px solid #D8E2E9;padding:6px 12px;margin:6px 0;background:#fff;border-radius:0 8px 8px 0}
    .step.ok{border-color:#1E8E5A}.step.warn{border-color:#B7791F}.step.error{border-color:#C0392B}.step.abstain{border-color:#0B7A70}.step.skipped{border-color:#8EA3B5}
    </style>""",
    unsafe_allow_html=True,
)

try:
    CFG = config.load()
except config.ConfigError as exc:
    st.error(f"Configuration problem: {exc}")
    st.stop()


@st.cache_resource(show_spinner=False)
def get_client():
    return vertex.VertexClient(CFG)


def get_conn():
    # one short-lived connection per interaction keeps Streamlit reruns safe
    return db.connect(CFG)


def chip(ok: bool | None, text: str) -> str:
    cls = "skip" if ok is None else ("ok" if ok else "bad")
    return f'<span class="chip {cls}">{text}</span>'


PAGES = ["Dashboard", "Knowledge Ingestion", "Retrieval Explorer", "RAG Playground", "Execution Trace", "Evaluation Centre"]
page = st.sidebar.radio("Nexora RAG Console", PAGES)
st.sidebar.caption("Local data, shared inference. Extracted text and retrieved passages are sent to the model endpoints. Use fictional content only.")


def run_rag(question: str, k: int) -> rag.RagResult:
    client = get_client()
    with get_conn() as conn:
        return rag.run(question, k, CFG, client.embed_query, lambda v, kk: db.search(conn, v, kk), client.chat)


# ------------------------------------------------------------------ Dashboard
if page == "Dashboard":
    st.title("RAG System Overview")
    try:
        with get_conn() as conn:
            s = db.stats(conn)
        db_ok, stat = True, s
    except Exception as exc:  # noqa: BLE001
        db_ok, stat = False, {"error": str(exc)}
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Database", "connected" if db_ok else "unreachable")
    c2.metric("Indexed documents", stat.get("documents", {}).get("ready", 0) if db_ok else "n/a")
    c3.metric("Chunks", stat.get("chunks", 0) if db_ok else "n/a")
    c4.metric("Configured embedding dimension", CFG.embed_dim or "not set")
    if not db_ok:
        st.error(f"Database error: {stat['error']}")
    else:
        failed = stat["documents"].get("failed", 0)
        dims = stat["vector_dims"]
        match = stat["schema_dim"] == CFG.embed_dim and all(d == CFG.embed_dim for d in dims)
        st.markdown(
            chip(match, f"schema vector({stat['schema_dim']}) vs EMBED_DIM {CFG.embed_dim}")
            + chip(failed == 0, f"{failed} failed documents")
            + chip(bool(dims), f"vectors stored: {sum(dims.values())}"),
            unsafe_allow_html=True,
        )
        if dims and len(dims) > 1:
            st.error(f"Mixed vector sizes found: {dims}. Re-embed all chunks with one model. See INC-301.")
    st.subheader("Endpoint connectivity")
    st.caption("These calls reach the shared endpoints, so they run only when you click.")
    b1, b2 = st.columns(2)
    if b1.button("Test chat endpoint"):
        try:
            st.success(f"Chat OK: {get_client().chat('Reply with the single word: ready')[:100]!r}")
        except Exception as exc:  # noqa: BLE001
            st.error(f"{type(exc).__name__}: {exc}")
    if b2.button("Test embedding endpoint"):
        try:
            v = get_client().embed_query("connectivity test")
            st.success(f"Embedding OK: vector length {len(v)}")
        except Exception as exc:  # noqa: BLE001
            st.error(f"{type(exc).__name__}: {exc}")

# ------------------------------------------------------------------ Ingestion
elif page == "Knowledge Ingestion":
    st.title("Knowledge Ingestion")
    uploads = st.file_uploader("Upload Nexora documents (PDF, TXT, MD)", accept_multiple_files=True, type=["pdf", "txt", "md"])
    use_pack = st.checkbox("Use the bundled Nexora sample pack (data/nexora)")
    if st.button("Ingest", type="primary"):
        items = [(u.name, u.getvalue()) for u in uploads]
        if use_pack:
            items += [(p.name, p.read_bytes()) for p in sorted((config.ROOT / "data" / "nexora").glob("*.pdf"))]
        if not items:
            st.warning("Choose files or tick the sample pack first.")
        reports = []
        client = get_client() if items else None
        with get_conn() as conn:
            for name, data in items:
                box = st.status(f"{name}", expanded=False)
                rep = ingest.ingest_file(conn, client, CFG, name, data, on_stage=lambda s, r, b=box: b.write(f"stage: {s}"))
                box.update(label=f"{name}: {rep.status}", state="complete" if rep.status != "failed" else "error")
                if rep.error:
                    box.write(rep.error)
                reports.append(rep)
        st.session_state["reports"] = reports
    for rep in st.session_state.get("reports", []):
        with st.expander(f"{rep.filename} | {rep.status} | {rep.pages} pages | {rep.chunks} chunks"):
            if rep.error:
                st.warning(rep.error)
            if rep.stage_ms:
                st.caption("  ".join(f"{k}: {v:.0f} ms" for k, v in rep.stage_ms.items()))
            t1, t2 = st.tabs(["Extraction preview", "Chunks"])
            for pg, txt in rep.preview[:3]:
                t1.markdown(f"**Page {pg}**")
                t1.text(txt[:1200])
            for c in rep.chunk_preview[:12]:
                t2.markdown(f"**Chunk {c.index} · page {c.page} · {len(c.text)} characters**")
                t2.text(c.text)
    st.subheader("Database")
    try:
        with get_conn() as conn:
            docs = db.list_documents(conn)
        st.dataframe(pd.DataFrame(docs), use_container_width=True, hide_index=True)
        failed = [d for d in docs if d["status"] == "failed"]
        for d in failed:
            st.error(f"{d['filename']} failed: {d['error']}")
    except Exception as exc:  # noqa: BLE001
        st.error(f"Database error: {exc}")

# ------------------------------------------------------------------ Retrieval
elif page == "Retrieval Explorer":
    st.title("Retrieval Explorer")
    q = st.text_input("Question", "What is the acknowledgement target for a P1 incident?")
    k = st.slider("Top-K", 1, 10, CFG.top_k)
    if st.button("Retrieve", type="primary"):
        import time

        try:
            t = time.perf_counter()
            vec = get_client().embed_query(q)
            t_embed = (time.perf_counter() - t) * 1000
            with get_conn() as conn:
                hits = db.search(conn, vec, k)
            st.markdown(chip(True, f"query embedded: {len(vec)} dims, {t_embed:.0f} ms") + chip(bool(hits), f"{len(hits)} chunks"), unsafe_allow_html=True)
            st.caption("Cosine distance = 1 − cosine similarity. Lower means the passage looks more like the question. It does not mean the passage is correct.")
            for i, h in enumerate(hits, 1):
                weak = h.distance > CFG.abstain_distance
                with st.expander(f"S{i} · {h.filename} · page {h.page} · distance {h.distance:.3f}" + ("  (above abstain threshold)" if weak else ""), expanded=i == 1):
                    st.progress(max(0.0, min(1.0, 1 - h.distance)))
                    st.text(h.content)
        except Exception as exc:  # noqa: BLE001
            st.error(f"{type(exc).__name__}: {exc}")

# ------------------------------------------------------------------ Playground
elif page == "RAG Playground":
    st.title("RAG Playground")
    q = st.text_input("Ask Nexora", "What is the acknowledgement target and update frequency for a P1 incident?")
    k = st.slider("Top-K", 1, 10, CFG.top_k)
    if st.button("Ask", type="primary"):
        with st.spinner("Running pipeline"):
            st.session_state["last"] = run_rag(q, k)
    res = st.session_state.get("last")
    if res:
        st.markdown(
            chip(not res.abstained, "answered" if not res.abstained else f"abstained: {res.reason}")
            + chip(None, f"retrieval {res.retrieval_ms:.0f} ms")
            + chip(None, f"generation {res.generation_ms:.0f} ms"),
            unsafe_allow_html=True,
        )
        (st.info if res.abstained else st.success)(res.answer)
        if res.flagged_chunks:
            st.warning("Possible prompt injection found in retrieved text and treated as data: " + ", ".join(res.flagged_chunks))
        if res.citations:
            st.subheader("Citations")
            for c in res.citations:
                st.write(f"[{c.tag}] {c.filename}, page {c.page} (chunk {c.chunk_id})")
        st.subheader("Retrieved evidence")
        for i, h in enumerate(res.hits, 1):
            with st.expander(f"S{i} · {h.filename} · page {h.page} · distance {h.distance:.3f}"):
                st.text(h.content)

# ------------------------------------------------------------------ Trace
elif page == "Execution Trace":
    st.title("Execution Trace")
    res = st.session_state.get("last")
    if not res:
        st.info("Ask a question in the RAG Playground first.")
    else:
        st.write(f"**Question:** {res.question}")
        for s in res.steps:
            st.markdown(f'<div class="step {s.status}"><b>{s.name}</b> <span style="float:right;color:#566B7C">{s.ms:.0f} ms</span><br>{s.detail}</div>', unsafe_allow_html=True)
        if res.prompt:
            with st.expander("Assembled prompt sent to the chat endpoint"):
                st.code(res.prompt, language="text")
        if res.raw_answer:
            with st.expander("Raw model output"):
                st.code(res.raw_answer, language="text")

# ------------------------------------------------------------------ Evaluation
else:
    st.title("Evaluation Centre")
    qs = evaluate.load_questions()
    st.caption(f"{len(qs)} scenarios from eval/questions.json. Flags: retrieved expected source, citations resolve, grounded in evidence, behaviour correct.")
    if st.button("Run evaluation", type="primary"):
        rows = []
        bar = st.progress(0.0)
        for i, q in enumerate(qs, 1):
            rows.append(evaluate.score_one(q, run_rag(q["question"], CFG.top_k)))
            bar.progress(i / len(qs))
        st.session_state["eval"] = rows
    rows = st.session_state.get("eval")
    if rows:
        s = evaluate.summarise(rows)
        a, b, c = st.columns(3)
        a.metric("Scenarios passed", f"{s['passed']}/{s['total']}")
        b.metric("Score", f"{s['score_pct']}%")
        c.metric("Average latency", f"{s['avg_latency_s']} s")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "id": r.id, "result": "PASS" if r.passed else "FAIL", "retrieved": r.retrieved_expected,
                        "cited": r.citations_ok, "grounded": r.grounded, "behaviour": r.behaviour_ok,
                        "latency_s": round(r.latency_s, 2), "answer": r.answer, "note": r.reason,
                    }
                    for r in rows
                ]
            ),
            use_container_width=True, hide_index=True,
        )
