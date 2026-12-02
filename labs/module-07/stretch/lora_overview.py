"""LoRA and QLoRA at overview level: the arithmetic behind "a big model on one modest GPU" (guide §7.1). Runs anywhere, needs nothing.

    python stretch/lora_overview.py
"""

from __future__ import annotations

PARAMS = 8e9                      # an 8B open model
D_MODEL, LAYERS, TARGETS, RANK = 4096, 32, 2, 16     # adapters on q_proj and v_proj of every layer


def gigabytes(params: float, bits: int) -> float:
    return params * bits / 8 / 1e9


def lora_params(d: int, layers: int, targets: int, rank: int) -> int:
    """Each adapted ``d x d`` matrix gains ``A: d x r`` and ``B: r x d``."""
    return layers * targets * rank * (d + d)


if __name__ == "__main__":
    for bits in (16, 8, 4):
        print(f"8B weights at {bits:>2} bits: {gigabytes(PARAMS, bits):4.1f} GB")
    n = lora_params(D_MODEL, LAYERS, TARGETS, RANK)
    print(f"\nLoRA r={RANK} on q_proj, v_proj of {LAYERS} layers: {n / 1e6:.1f}M trainable parameters "
          f"= {100 * n / PARAMS:.2f}% of the model")
    print("(weights only: activations and optimiser state come on top)")
