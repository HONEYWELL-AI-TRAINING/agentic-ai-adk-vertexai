# Nexora Private Knowledge AI: Lab 03 kit

Reference implementation for the RAG lab. Shared Gemma 3 1B IT and EmbeddingGemma endpoints on Vertex AI; local PostgreSQL 18 + pgvector; Python; Streamlit.
All Nexora content is fictional. Extracted text and retrieved passages are sent to the shared endpoints, so never ingest real confidential documents.

## Run order (matches the playbook phases)
```
pip install -r requirements.txt
cp .env.example .env                       # fill in the values from your instructor
python scripts/00_check_env.py             # Phase 1
python scripts/01_probe_endpoints.py       # Phase 2  -> prints EMBED_DIM, copy it into .env
python scripts/02_init_db.py               # Phases 3-4
streamlit run app.py                       # Phases 5-13 in the console
```
CLI equivalents: `03_ingest.py`, `04_ask.py "question"`, `05_evaluate.py`. Offline tests: `python -m pytest -q`.

## Layout
| Path | Role |
|---|---|
| `src/nexora_rag/vertex.py` | endpoint clients, response parsing, dimension guard, query/document prefixes |
| `src/nexora_rag/chunking.py` `ingest.py` `db.py` | extract, chunk, embed, persist, search |
| `src/nexora_rag/prompt.py` `citations.py` `rag.py` | grounding rules, injection handling, citations, abstention, trace |
| `src/nexora_rag/evaluate.py`, `eval/questions.json` | Evaluation Centre |
| `sql/001_init.sql.tpl` | schema, rendered with the live dimension |
| `data/nexora/*.pdf` | fictional knowledge pack (regenerate: `scripts/make_sample_docs.py`) |

## What is verified and what is not
Verified offline: chunking, prompt construction, injection flagging, citation resolution, abstention, false-execution guard, response parsing, scoring.
Not verifiable without your environment: live Vertex calls and PostgreSQL. The endpoint request format is set in `.env` from the sample request on each endpoint, never assumed.

## Incident switches (instructor)
- INC-301: set `EMBED_DIM` to a wrong value before `02_init_db.py`, or edit the column size.
- INC-302: set `CHUNK_SIZE=120` or `TOP_K=1`, re-ingest after deleting documents.
- INC-303: `nexora_contractor_onboarding_notes.pdf` already carries the injected instruction.
