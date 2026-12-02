"""Name the pattern in a pair of loss curves (guide §5.4). The reference version; Lab 02 Part 4 has you write it first."""

from __future__ import annotations

TOLERANCE = 0.03          # a change smaller than this share of the loss is noise


def diagnose(train: list[float], validation: list[float]) -> tuple[str, str]:
    """Return (pattern, what to do about it)."""
    if train[0] > 10:
        return "data problem", "The first loss is above 10: check truncation, the format and the labels before tuning again."
    best = min(range(len(validation)), key=lambda i: validation[i])
    if validation[-1] > validation[best] * (1 + TOLERANCE) and train[-1] < train[best]:
        return "overfitting", (f"Validation loss was lowest at evaluation {best + 1} of {len(validation)} while training loss "
                               "kept falling: use that checkpoint, or fewer epochs, or more varied data.")
    tail = validation[-3:]
    if len(tail) == 3 and (tail[0] - tail[-1]) / tail[0] > TOLERANCE:
        return "still learning", "Validation loss is still falling: more epochs, a higher learning-rate multiplier, or more data."
    return "converged", "Validation loss has flattened: judge the checkpoint on the task metric, not the loss."
