# service_desk_agent/plain_rag.py: the baseline chain (retrieve once, stuff the prompt, answer) (Module 3 guide §2.1)
"""Plain RAG: your code decides that every turn retrieves, with the user's words, from one index."""

from __future__ import annotations

import os

from google.adk.models.llm_request import LlmRequest
from google.adk.models.registry import LLMRegistry
from google.genai import types

from . import kb

PLAIN_PROMPT = """Answer the question using only the context below. Cite source IDs in brackets.
If the context does not contain the answer, say so.

Context:
{context}

Question: {question}"""


async def plain_rag(question: str, k: int = 5) -> dict:
    rows = await kb.hybrid_search(question, top=k)              # the raw question, one source, no filters
    context = "\n\n".join(f"[{r['doc_id']}] {r['body'][:1200]}" for r in rows)
    llm = LLMRegistry.new_llm(os.environ["AGENT_MODEL"])
    request = LlmRequest(model=llm.model, contents=[types.Content(role="user", parts=[
        types.Part(text=PLAIN_PROMPT.format(context=context, question=question))])])
    answer, prompt_tokens = "", 0
    async for response in llm.generate_content_async(request, stream=False):
        if response.content and response.content.parts:
            answer += "".join(p.text or "" for p in response.content.parts)
        if response.usage_metadata:
            prompt_tokens += response.usage_metadata.prompt_token_count or 0
    return {"answer": answer, "retrieved": [r["doc_id"] for r in rows], "prompt_tokens": prompt_tokens}
