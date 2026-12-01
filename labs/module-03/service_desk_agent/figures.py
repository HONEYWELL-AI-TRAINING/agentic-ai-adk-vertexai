# service_desk_agent/figures.py: multimodal RAG over figures (Lab 05; Module 3 guide §7.2-§7.3)
"""Multi-vector retrieval for images: search text that describes a figure, then hand the model the figure.

* ``describe_figure``: one multimodal model call writes a searchable description of an image.
* ``index_figures``: several vectors per figure (its description and its title), each pointing
  at the figure as its parent. This is §7.3's ``kb_vectors`` idea with images as the parents.
* ``search_figures``: an ADK tool. The best vector per figure ranks the figures, and each
  match is saved as an artifact (the dev UI shows it).
* ``attach_figures``: a ``before_model_callback`` that puts the matched images into the next
  model request. ADK's ``load_artifacts`` tool does not do it for this agent: verified on
  2.15.1, with ``static_instruction`` plus a templated ``instruction`` the instruction is
  placed after the tool result, and ``load_artifacts`` only attaches an artifact when its own
  result is the last item in the request.
* ``answer_with_figures``: the single-call version: question plus images, one model call.

Offline, the stand-in reads a figure's ID from its PNG metadata and answers from the facts
the generator drew (``data/figures.json``). Gemini reads the pixels.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.registry import LLMRegistry
from google.adk.tools import ToolContext
from google.genai import types

from . import kb
from .tools import _find_data_dir

DESCRIBE_PROMPT = """Describe this figure for a search index used by on-call engineers.
Name the services, the metrics, the times (UTC) and the values a reader would look up,
and any change IDs (CR-, DEP-) it marks. Write 2-4 plain sentences, no markdown."""

INDEX: list[dict] = []          # the multi-vector index: one row per vector, each with a parent figure ID


def load_figures() -> list[dict]:
    """The figure manifest, each entry with its PNG bytes (drawn by data/make_figures.py if missing)."""
    data = _find_data_dir()
    figures = json.loads((data / "figures.json").read_text(encoding="utf-8"))
    if not all((data / "figures" / f["file"]).is_file() for f in figures):
        subprocess.run([sys.executable, str(data / "make_figures.py")], check=True, capture_output=True)
    return [f | {"png": (data / "figures" / f["file"]).read_bytes()} for f in figures]


async def _generate(parts: list[types.Part]) -> str:
    llm = LLMRegistry.new_llm(os.environ["AGENT_MODEL"])
    request = LlmRequest(model=llm.model, contents=[types.Content(role="user", parts=parts)])
    text = ""
    async for response in llm.generate_content_async(request, stream=False):
        if response.content and response.content.parts:
            text += "".join(p.text or "" for p in response.content.parts)
    return text.strip()


async def describe_figure(png: bytes) -> str:
    """One multimodal call: a searchable text description of the image."""
    return await _generate([types.Part(text=DESCRIBE_PROMPT), types.Part.from_bytes(data=png, mime_type="image/png")])


async def index_figures(figures: list[dict]) -> list[dict]:
    """Return the multi-vector index rows for these figures.

    For each figure, write a description with ``describe_figure``, then embed two texts with
    ``kb.embed(..., "RETRIEVAL_DOCUMENT")``: the description and the title. Each row is a dict
    with ``parent`` (the figure ID), ``kind`` ("description" or "title"), ``text`` and ``vector``.
    """
    # TODO (Lab 05 Part 3): build the multi-vector index rows.
    #   For each figure: description = await describe_figure(fig["png"]); embed the description and
    #   fig["title"] in ONE kb.embed(..., "RETRIEVAL_DOCUMENT") call; append one row per text:
    #   {"parent": fig["id"], "kind": "description" or "title", "text": <the text>, "vector": <its vector>}.
    raise NotImplementedError("Lab 05 Part 3: implement index_figures()")


async def build_index() -> int:
    """Index every figure into INDEX; returns the number of vectors."""
    INDEX.clear()
    INDEX.extend(await index_figures(load_figures()))
    return len(INDEX)


def _distance(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return 1.0 - dot / norm if norm else 1.0


async def rank_figures(query: str, top_k: int = 2) -> list[tuple[str, float]]:
    """(figure ID, best distance) for the top_k figures: the best vector per parent wins."""
    if not INDEX:
        raise RuntimeError("The figure index is empty: run figures.build_index() first (Lab 05 Part 3).")
    [qvec] = await kb.embed([query], "RETRIEVAL_QUERY")
    best: dict[str, float] = {}
    for row in INDEX:
        d = _distance(qvec, row["vector"])
        best[row["parent"]] = min(d, best.get(row["parent"], 2.0))
    return sorted(best.items(), key=lambda pair: (pair[1], pair[0]))[:top_k]


async def search_figures(query: str, tool_context: ToolContext, top_k: int = 2) -> dict:
    """Search dashboards, timelines and architecture diagrams, and attach the matching images.

    Use it for what a chart or diagram shows: when a metric changed, how long a spike
    lasted, what a component calls. The matching images are attached to your next
    request: read them before you answer, and cite each figure's cite number.

    Args:
        query: A few keywords, e.g. "payments-api error rate overnight".
        top_k: How many figures to return, 1 to 3.
    """
    try:
        ranked = await rank_figures(query, max(1, min(top_k, 3)))
    except RuntimeError as exc:
        return {"status": "error", "error_message": str(exc)}
    by_id = {f["id"]: f for f in load_figures()}
    descriptions = {r["parent"]: r["text"] for r in INDEX if r["kind"] == "description"}
    out = []
    for fig_id, distance in ranked:
        fig = by_id[fig_id]
        await tool_context.save_artifact(fig["file"], types.Part.from_bytes(data=fig["png"], mime_type="image/png"))
        out.append({"id": fig_id, "title": fig["title"], "caption": descriptions.get(fig_id, ""),
                    "artifact": fig["file"], "distance": round(distance, 3)})
    return {"status": "success", "figures": out}


ATTACHED = "Figures from search_figures, in result order:"


async def attach_figures(callback_context: CallbackContext, llm_request: LlmRequest) -> None:
    """before_model_callback: after search_figures, add the matched images to the request."""
    for content in reversed(llm_request.contents):
        for part in content.parts or []:
            response = part.function_response
            if response and response.name == "search_figures":
                parts = [types.Part(text=ATTACHED)]
                for fig in (response.response or {}).get("figures", []):
                    image = await callback_context.load_artifact(fig["artifact"])
                    if image:
                        parts += [types.Part(text=f"{fig['id']} ({fig['artifact']}):"), image]
                llm_request.contents.append(types.Content(role="user", parts=parts))
                return None
    return None


async def answer_with_figures(question: str, figures: list[dict]) -> str:
    """One multimodal call: the question plus the figures' images. Cites figures as [FIG-..]."""
    parts = [types.Part(text=f"{question}\nAnswer from the figures only, and cite each one you use as [FIG-..].")]
    for fig in figures:
        parts += [types.Part(text=f"Figure {fig['id']}: {fig['title']}"),
                  types.Part.from_bytes(data=fig["png"], mime_type="image/png")]
    return await _generate(parts)


def multimodal_app():
    """The Solution Build plus search_figures and load_artifacts, with the same self-check."""
    from google.adk import Workflow

    from . import agent_m03
    from .context_policy import enforce_budget

    agent = agent_m03.rag_agent.clone(update={
        "tools": [*agent_m03.rag_agent.tools, search_figures],
        "before_model_callback": [enforce_budget, attach_figures],    # the budget first, then the images
    })
    flow = Workflow(name="multimodal_rag", edges=[
        ("START", agent, agent_m03.verify_answer),
        (agent_m03.verify_answer, {"REVISE": agent, "DONE": agent_m03.deliver}),
    ])
    return agent_m03.build_app(flow)
