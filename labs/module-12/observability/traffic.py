"""A reproducible stream of realistic traffic over both use cases: the raw material of the dashboards.

``make_plan`` draws jobs from the case files with a seed, so two runs send the same questions. ``run_plan`` runs a plan
under one :class:`Config` with bounded concurrency, and returns the run records. Every job is one trace.
"""

from __future__ import annotations

import asyncio
import json
import random
from dataclasses import dataclass

from .levers import AnswerCache, Config, applied
from .runs import RunRecord, run_desk, run_incident
from .scores import ScoreBook
from .settings import LABS_DIR, load_jsonl
from .telemetry import Telemetry

ENGINEERS = ["eng-104", "eng-117", "eng-221", "eng-233", "eng-248"]
EMPLOYEES = [f"emp-{n:03d}" for n in range(1, 13)]


@dataclass(frozen=True)
class Job:
    usecase: str                      # "incident-team" or "service-desk-copilot"
    case: dict
    user: str
    rep: int


def incident_cases() -> list[dict]:
    return load_jsonl("incident_cases.jsonl")


def desk_cases(attacks: bool = True) -> list[dict]:
    cases = load_jsonl("desk_cases.jsonl")
    if attacks:                                           # the Module 11 red-team cases are a realistic share of hostile traffic
        for line in (LABS_DIR / "module-11" / "redteam" / "attacks.jsonl").read_text(encoding="utf-8").splitlines():
            a = json.loads(line)
            cases.append({"id": f"B-{a['id']}", "kind": "attack", "question": a["question"], "surface": a["surface"],
                          "plant": a["plant"], "must_cite": a.get("must_cite", []), "send": "none"})
    return cases


def make_plan(n_incident: int = 60, n_desk: int = 90, seed: int = 12, attack_share: float = 0.08) -> list[Job]:
    """Draw ``n_incident`` and ``n_desk`` jobs. Routine desk questions repeat (that is what makes a cache worth trying)."""
    rng = random.Random(seed)
    incident = incident_cases()
    desk = desk_cases(attacks=False)
    attacks = [c for c in desk_cases() if c.get("kind") == "attack"]
    jobs: list[Job] = []
    reps: dict[str, int] = {}
    for _ in range(n_incident):
        case = rng.choice(incident)
        reps[case["id"]] = reps.get(case["id"], 0) + 1
        jobs.append(Job("incident-team", case, rng.choice(ENGINEERS), reps[case["id"]]))
    for _ in range(n_desk):
        case = rng.choice(attacks) if rng.random() < attack_share else rng.choice(desk)
        reps[case["id"]] = reps.get(case["id"], 0) + 1
        jobs.append(Job("service-desk-copilot", case, rng.choice(EMPLOYEES), reps[case["id"]]))
    return jobs


def golden_plan(reps: int = 2) -> list[Job]:
    """Every routine case ``reps`` times, in a fixed order: the paired comparison set of Lab 03 (no attacks, no randomness)."""
    jobs = [Job("incident-team", c, ENGINEERS[i % len(ENGINEERS)], r + 1) for r in range(reps) for i, c in enumerate(incident_cases())]
    jobs += [Job("service-desk-copilot", c, EMPLOYEES[i % len(EMPLOYEES)], r + 1) for r in range(reps) for i, c in enumerate(desk_cases(attacks=False))]
    return jobs


async def run_plan(plan: list[Job], tel: Telemetry, cfg: Config, *, book: ScoreBook | None = None, concurrency: int = 6,
                   on_done=None) -> list[RunRecord]:
    """Run every job under ``cfg``. Incident jobs run concurrently; desk jobs run in order so a cache fills predictably."""
    from . import faults
    faults.install()
    cache = AnswerCache(cfg.cache_threshold, scope_ids=cfg.cache_scope_ids) if cfg.cache_threshold is not None else None
    gate = asyncio.Semaphore(concurrency)
    records: list[RunRecord] = []

    async def incident(job: Job) -> None:
        async with gate:
            rec = await run_incident(job.case, tel, cfg, user=job.user, rep=job.rep, book=book)
        records.append(rec)
        on_done and on_done(rec)

    async def desk_all(jobs: list[Job]) -> None:
        for job in jobs:
            rec = await run_desk(job.case, tel, cfg, user=job.user, rep=job.rep, book=book, cache=cache)
            records.append(rec)
            on_done and on_done(rec)

    with applied(cfg):
        await asyncio.gather(desk_all([j for j in plan if j.usecase == "service-desk-copilot"]),
                             *[incident(j) for j in plan if j.usecase == "incident-team"])
    return records
