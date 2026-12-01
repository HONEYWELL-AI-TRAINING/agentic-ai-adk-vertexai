# Lab 05 — Multimodal RAG: parent documents and figures

| | |
| --- | --- |
| **Level** | Intermediate → Advanced (stretch) |
| **Duration** | ~30 minutes |
| **Covers** | T6 stretch: parent-document and multi-vector retrieval, extended to images |
| **Guide sections** | §7.2 · §7.3 · §5.3 · §6.1 |
| **Notebook** | [`notebooks/lab-05-multimodal-rag.ipynb`](notebooks/lab-05-multimodal-rag.ipynb) · solution in [`solutions/`](solutions/lab-05-multimodal-rag.ipynb) |
| **You will need** | Labs 01–03 (the Solution Build). `pillow` draws the figures on first use. Gemini reads the images; offline, the stand-in reads a metadata tag instead. |

## Learning objectives

By the end of this lab you will be able to:

1. Return a matched chunk's parent section, and state its token cost.
2. Show that some evidence lives only in figures, where text retrieval cannot reach it.
3. Build a multi-vector index whose vectors point at images as their parents.
4. Answer from images in one multimodal call and inside the agent, with citations.
5. Explain why ADK's `load_artifacts` does not attach images to this agent, and what does.
6. Weigh multimodal answers against their extra prompt tokens.

---

## Part 1 — Parent-document retrieval (5 min)

Small chunks match precisely but arrive as fragments; whole sections carry context but dilute the
embedding. Match the chunk, return its parent (guide §7.2). In this schema the parent is the
`doc_id`, so it is one more query:

```sql
-- service_desk_agent/kb.py: PARENT_SQL
SELECT doc_id, min(title) AS title, string_agg(body, E'\n\n' ORDER BY id) AS body
FROM kb_chunks
WHERE doc_id = ANY(%(ids)s)            -- doc_ids from hybrid_search
GROUP BY doc_id
```

**Expected:**

```
matched RB:payments-api#database-connections: 651 characters
parent  RB:payments-api#database-connections: 3,371 characters (5.2x the tokens)
```

Full context, at about five times the tokens. Use it where the answer needs the surrounding table or
procedure, and budget it (Module 2 §4.1).

## Part 2 — Evidence that lives only in figures (4 min)

`data/make_figures.py` draws four synthetic figures with Pillow on first use (they are generated, not
committed, so you can read exactly what each one shows):

| ID | Figure | What only the figure shows |
| -- | ------ | -------------------------- |
| FIG-01 | payments-api: serving pods and 5xx error rate overnight | Errors rise at 00:58 and peak at 6.1% at 01:20; flat through the CR-3309 window |
| FIG-02 | postgres-payments: replica lag and connections | Replica lag peaked at 14 s at 22:18 and was back to 0 by 22:33 |
| FIG-03 | payments-api pod start-up timeline | 35 s of the 41 s start-up is the cache warm-up |
| FIG-04 | payments-api dependency map | The warm-up reads from the postgres-payments **replica** |

The notebook displays FIG-01 inline. Then it asks the text-only Solution Build the three figure questions in `data/figure_questions.jsonl`.

**Expected (offline):**

```
V01 agentic  ❌ calls=2+1g tokens= 4,319  tools=search_knowledge
    The documents I can search do not show that. The closest is RB:payments-api#service-overview (payments-api run
V02 agentic  ❌ calls=2+1g tokens= 4,804  tools=search_knowledge
V03 agentic  ❌ calls=2+1g tokens= 4,440  tools=search_knowledge
    The documents I can search do not show that. The closest is RB:payments-api#cache-warm-up (payments-api runboo
```

The runbook says the cache is "rebuilt from postgres-payments", but not that it reads the replica. The
error-rate timing and the replica lag exist nowhere in text.

## Part 3 — Index figures with several vectors each (TODO, 8 min)

```mermaid
flowchart LR
    IMG["Figure (PNG)"] --> DESC["describe_figure:<br/>one multimodal call<br/>at indexing time"]
    DESC --> V1["vector: description"]
    IMG --> T["title"] --> V2["vector: title"]
    V1 --> P["parent: FIG-01"]
    V2 --> P
    Q["Query"] --> BEST["best vector<br/>per parent"]
    BEST --> P
    P --> ANS["The image goes to<br/>the model"]

    style IMG fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style DESC fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style V1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style V2 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style P fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
    style Q fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style BEST fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style ANS fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Multi-vector retrieval indexes several vectors that all point at the same parent (guide §7.3). Here
the parent is an image. `describe_figure` asks the multimodal model, once per figure, for a searchable
description (`DESCRIBE_PROMPT`: services, metrics, times, values, change IDs). You complete
`index_figures` in the `%%writefile ../service_desk_agent/figures.py` cell:

```python
# (notebook) TODO, in figures.index_figures
    # For each figure: description = await describe_figure(fig["png"]); embed the description and
    # fig["title"] in ONE kb.embed(..., "RETRIEVAL_DOCUMENT") call; append one row per text:
    # {"parent": fig["id"], "kind": "description" or "title", "text": <the text>, "vector": <its vector>}.
```

`rank_figures` (given) keeps the best vector per parent, the in-memory twin of §7.3's
`SELECT doc_id, min(embedding <=> q) … GROUP BY doc_id`.

**Expected (offline):**

```
FIG-01 description: payments-api: serving pods and 5xx error rate, 27-28 Nov (UTC). Line chart of payments-api overnight, 21:00 to 07:40 UTC. ...

V01 -> [('FIG-01', 0.552786404500042), ('FIG-03', 0.5757359312880714)]
✅ V01: FIG-01 ranks first
V02 -> [('FIG-02', 0.4781096236398892), ('FIG-04', 0.6580840714167705)]
✅ V02: FIG-02 ranks first
V03 -> [('FIG-04', 0.3503177564446964), ('FIG-03', 0.3697162962594861)]
✅ V03: FIG-04 ranks first

✅ Part 3 checks passed
```

| Option | How | Trade-off |
| ------ | --- | --------- |
| Description vectors (this lab) | A model describes each image once; you embed the text | One model call per image at indexing; descriptions can miss details |
| Multimodal embeddings | `gemini-embedding-2` puts images and text in one vector space | No description step, but nothing human-readable to grade or cite |
| Both | Description and image vectors, both pointing at the parent | The best recall, two indexes to keep in sync |

## Part 4 — Answer with the image (8 min)

**One call.** `answer_with_figures` sends the question with the matched images
(`types.Part.from_bytes(data=png, mime_type="image/png")`) and asks for `[FIG-..]` citations.

**Expected (offline):**

```
When did the payments-api error rate start rising, compared with last night's changes?
The 5xx error rate started rising at 00:58, peaked at 6.1% at 01:20 and has stayed near 4.5% since [FIG-01]. Serving pods dropped from 3 to 2 at 00:55, 15 minutes after DEP-8812 started at 00:40 [FIG-01]. ...
```

**In the agent.** `figures.multimodal_app()` is the Solution Build with one more tool, `search_figures`,
and one more `before_model_callback`, `attach_figures`. `search_figures` saves each match as an
artifact (the dev UI shows it); `attach_figures` puts the matched images into the next model request.
The workflow and its self-check are unchanged.

```python
# service_desk_agent/figures.py (excerpt)
agent = agent_m03.rag_agent.clone(update={
    "tools": [*agent_m03.rag_agent.tools, search_figures],
    "before_model_callback": [enforce_budget, attach_figures],    # the budget first, then the images
})
```

> **Common trap (verified on ADK 2.15.1):** Reaching for ADK's `load_artifacts` tool. It attaches an
> artifact only when its own result is the **last** item in the request. This agent uses
> `static_instruction` plus a templated `instruction`, and ADK places the templated instruction after
> tool results (Module 2 §7.1), so `load_artifacts` silently attaches nothing and the model answers
> without the image. An agent with a plain `instruction` does get the image. `attach_figures` adds the
> images explicitly, whatever the instruction layout.

**Expected (offline):**

```
→ search_figures({"query": "CR-3309 replica patch affect postgres-payments long"})
   ← search_figures: 2 figures ["FIG-02[1]", "FIG-04[2]"]
   ⟲ REVISE (brief to the agent): self-check failed: DEP-8812 appears in no evidence

V01 agentic  ✅ calls=2+0g tokens= 5,728  tools=search_figures
    The 5xx error rate started rising at 00:58, peaked at 6.1% at 01:20 and has stayed near 4.5% since [1]. ...
V02 agentic  ✅ calls=3+0g tokens= 7,811  tools=search_figures
    Replica lag peaked at 14 s at 22:18 during the CR-3309 replica patch and was back to 0 s by 22:33 [1]. ...
V03 agentic  ✅ calls=2+0g tokens= 5,685  tools=search_figures
    At start-up the cache warm-up reads the merchant routing cache from the postgres-payments replica [1]. ...
```

Look at the `REVISE` on V02. The model read DEP-8812's marker off the replica-lag chart, but FIG-02's
**description**, the only text in the evidence ledger, says "no change after 00:40" without naming
DEP-8812. The citation check can verify only what it can read, so it flagged a true statement, and the
one revision dropped it. Two fixes: ask `DESCRIBE_PROMPT` for every marked change ID (it does), and
keep the descriptions current when figures change.

## Part 5 — Measure (5 min)

**Expected (offline):**

```
text-only   correct 0/3   model calls   9   prompt tokens  13,563
multimodal  correct 3/3   model calls   7   prompt tokens  19,224
```

The multimodal agent makes fewer calls here (no grader call: figures are not graded) and uses about 40%
more prompt tokens, because every model call after `search_figures` carries the images. Offline, each
image is counted as a placeholder of 1,000 tokens (`IMAGE_TOKENS` in `_offline.py`): measure the real
figure on Gemini, where an image's token count depends on its size and the media resolution setting.

> **Engineering takeaway:** Attach only what the search matched, and only for the turn that needs it.
> An image in every request is the multimodal version of Module 2's naive agent.

---

## Checkpoint questions

<details>
<summary>1. Parent-document retrieval returned 5.2 times the tokens. When is that worth it?</summary>

When the answer depends on the surrounding table, procedure or caveat, as in a settings table whose
header row is in another chunk. For a one-line fact the matched chunk is enough. Decide per source, and
count the parent's tokens against the request budget.
</details>

<details>
<summary>2. Why index a description of the image instead of only the image's own embedding?</summary>

The description is text you can read, search with keywords, grade and cite, and the citation check can
verify against it. An image-only embedding finds the figure but gives the grader and the verifier
nothing to work with. Many teams index both.
</details>

<details>
<summary>3. The self-check flagged a true claim on V02. Is the check wrong?</summary>

It did its job: it verifies citations against the text it can read, and the description did not name
DEP-8812. A claim that only the pixels support is unverifiable to a text check. Improve the description
at indexing time, or verify image claims with a second multimodal call.
</details>

<details>
<summary>4. `load_artifacts` attached nothing, and nothing failed. How would you have caught it?</summary>

By reading the model request, not the tool trace: the dev UI's request view, or a test that asserts an
image part reaches the model. The tool call succeeded and returned the artifact names, so only the
request shows the image missing. Test the contract you depend on.
</details>

<details>
<summary>5. Which figures would you index first in a real operations knowledge base?</summary>

Those whose facts exist nowhere else: architecture and dependency diagrams, and the standard dashboards
linked from runbooks. Live dashboards are better queried as live data (a metrics tool) than indexed as
stale screenshots.
</details>

---

## Clean up

`data/figures/` is generated and git-ignored; delete it or keep it. Keep `outputs/m03_multimodal.jsonl`
for Module 10.

**Next module:** *Module 4 — Durable Workflows with LangGraph* rebuilds this flow as a LangGraph graph
with a Postgres checkpointer, parallel evidence gathering with the Send API and an interrupt before
escalation, then kills the process mid-run and resumes where it stopped.
