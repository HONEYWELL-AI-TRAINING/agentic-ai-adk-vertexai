"""One harness for every contender: accuracy with an interval, rare-category recall, valid replies, latency and cost (guide §6)."""

from __future__ import annotations

import json
import math
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from .classify import Classifier, Prediction
from .taxonomy import DATA, RARE

PRICING = json.loads((DATA / "pricing.json").read_text())


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for k successes in n trials: what 200 tickets can and cannot show (guide §6.2)."""
    if n == 0:
        return 0.0, 0.0
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - half, centre + half


def run(clf: Classifier, tickets: list[dict], workers: int = 1) -> list[Prediction]:
    """Classify every ticket. ``workers`` > 1 only helps a live model; it changes latency, never accuracy."""
    if workers <= 1:
        return [clf.classify(t) for t in tickets]
    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(clf.classify, tickets))


def macro_f1(preds: list[Prediction], tickets: list[dict]) -> float:
    gold = [t["category"] for t in tickets]
    f1s = []
    for c in set(gold):
        tp = sum(1 for p, g in zip(preds, gold) if p.code == c and g == c)
        fp = sum(1 for p, g in zip(preds, gold) if p.code == c and g != c)
        fn = sum(1 for p, g in zip(preds, gold) if p.code != c and g == c)
        f1s.append(0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
    return sum(f1s) / len(f1s)


def score(preds: list[Prediction], tickets: list[dict]) -> dict:
    gold = [t["category"] for t in tickets]
    right = sum(p.code == g for p, g in zip(preds, gold))
    rare = [(p, g) for p, g in zip(preds, gold) if g in RARE]
    rare_right = sum(p.code == g for p, g in rare)
    lat = sorted(p.latency_ms for p in preds if p.latency_ms is not None)
    n = len(preds)
    return {"n": n, "accuracy": right / n, "accuracy_ci": wilson(right, n), "macro_f1": macro_f1(preds, tickets),
            "rare_recall": rare_right / len(rare) if rare else float("nan"), "rare_n": len(rare), "rare_ci": wilson(rare_right, len(rare)),
            "valid_rate": sum(p.code is not None for p in preds) / n,
            "p50_ms": lat[len(lat) // 2] if lat else None, "p95_ms": lat[int(len(lat) * 0.95) - 1] if lat else None,
            "in_tokens": sum(p.input_tokens for p in preds) / n, "out_tokens": sum(p.output_tokens for p in preds) / n}


def paired(a: list[Prediction], b: list[Prediction], tickets: list[dict]) -> tuple[int, int]:
    """(tickets b got right and a got wrong, the other way round): two equal accuracies can hide very different errors."""
    gold = [t["category"] for t in tickets]
    return (sum(y.code == g and x.code != g for x, y, g in zip(a, b, gold)),
            sum(x.code == g and y.code != g for x, y, g in zip(a, b, gold)))


def confusions(preds: list[Prediction], tickets: list[dict], top: int = 5) -> list[tuple[str, str, int]]:
    c = Counter((t["category"], p.code) for p, t in zip(preds, tickets) if p.code != t["category"])
    return [(g, p or "<invalid>", n) for (g, p), n in c.most_common(top)]


def price_for(model: str, *, tuned_endpoint: bool, region: str) -> tuple[float, float]:
    """(input, output) USD per 1M tokens. A tuned endpoint costs 1.5 times the base outside the global endpoint (guide §6.3)."""
    p = PRICING["models"][model]
    if region == "global":
        return p["input"], p["output"]
    k = PRICING["tuned_endpoint_multiplier_non_global"] if tuned_endpoint else 1
    return p["input_non_global"] * k, p["output_non_global"] * k


def cost_per_1000(s: dict, price: tuple[float, float]) -> float:
    return 1000 * (s["in_tokens"] * price[0] + s["out_tokens"] * price[1]) / 1_000_000


def training_cost(model: str, tokens: int, epochs: int) -> float:
    """Training tokens are the dataset's tokens multiplied by the number of epochs."""
    return tokens * epochs * PRICING["models"][model]["tuning"] / 1_000_000


def break_even(training_usd: float, baseline_per_1000: float, tuned_per_1000: float) -> float:
    """Tickets after which tuning has paid for its training run, on token cost alone."""
    return 1000 * training_usd / (baseline_per_1000 - tuned_per_1000)


def pct(x: float) -> str:
    return "n/a" if x != x else f"{100 * x:.1f}%"


def table(rows: list[dict]) -> str:
    """Markdown comparison table. Each row: name, score (from ``score``), cost_per_1000 and an optional note."""
    out = ["| Contender | Accuracy (95% interval) | Macro-F1 | Rare-category recall | Valid replies | Tokens in / out | Cost per 1,000 |",
           "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        s = r["score"]
        lo, hi = s["accuracy_ci"]
        out.append(f"| {r['name']} | {pct(s['accuracy'])} ({pct(lo)}–{pct(hi)}) | {s['macro_f1']:.3f} | {pct(s['rare_recall'])} (n={s['rare_n']}) "
                   f"| {pct(s['valid_rate'])} | {s['in_tokens']:.0f} / {s['out_tokens']:.0f} | ${r['cost_per_1000']:.2f} |")
    return "\n".join(out)
