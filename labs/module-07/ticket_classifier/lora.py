"""A real adapter, small enough to read: LoRA and full fine-tuning of a linear classifier in NumPy (guide §3.1).

The "pre-trained model" is a classifier that knows the **domain** of a ticket (deploy, db, iam ...) from the training
tickets but not the house categories or rules. Tuning adapts it to the 44 categories in two ways:

* full fine-tuning updates every weight of ``W`` (``d x C`` numbers);
* LoRA freezes ``W0`` and learns ``delta = A @ B`` with ``A: d x r`` and ``B: r x C``, ``r(d + C)`` numbers.

``rank`` plays the part of Vertex AI's ``adapter_size``. Nothing here is Gemini; it is the same idea you can step
through with a debugger in a second.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .taxonomy import CODES, DOMAINS, domain

C = len(CODES)
INDEX = {c: i for i, c in enumerate(CODES)}


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def cross_entropy(logits: np.ndarray, y: np.ndarray) -> float:
    p = softmax(logits)
    return float(-np.log(p[np.arange(len(y)), y] + 1e-9).mean())


def encode(labels: list[str]) -> np.ndarray:
    return np.array([INDEX[c] for c in labels])


def adapter_param_count(d: int, c: int, rank: int | None) -> int:
    """Trainable numbers: ``d * c`` for full fine-tuning (``rank=None``), ``rank * (d + c)`` for LoRA."""
    return d * c if rank is None else rank * (d + c)


def pretrain_base(x: np.ndarray, labels: list[str], *, epochs: int = 60, lr: float = 0.5, seed: int = 0) -> np.ndarray:
    """The frozen base: a softmax classifier over **domains**, copied to every category of the domain.

    It separates "database" from "network" but cannot tell a deadlock from a full disk, and knows no house rule.
    """
    rng = np.random.default_rng(seed)
    dom_index = {d: i for i, d in enumerate(DOMAINS)}
    y = np.array([dom_index[domain(c)] for c in labels])
    w = np.zeros((x.shape[1], len(DOMAINS)), dtype=np.float32)
    for _ in range(epochs):
        order = rng.permutation(len(y))
        for s in range(0, len(y), 64):
            idx = order[s:s + 64]
            p = softmax(x[idx] @ w)
            p[np.arange(len(idx)), y[idx]] -= 1
            w -= lr * x[idx].T @ p / len(idx)
    return np.stack([w[:, dom_index[domain(c)]] for c in CODES], axis=1)


@dataclass
class Adapter:
    """``W0`` frozen, plus either a dense delta (``rank=None``) or a low-rank ``A @ B``."""

    w0: np.ndarray
    rank: int | None = None
    seed: int = 0
    a: np.ndarray = field(init=False)
    b: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        d, c = self.w0.shape
        rng = np.random.default_rng(self.seed)
        if self.rank is None:
            self.a, self.b = np.zeros((d, c), np.float32), np.zeros((0, 0), np.float32)
        else:
            self.a = (rng.standard_normal((d, self.rank)) * 0.05).astype(np.float32)   # A random, B zero: delta starts at 0
            self.b = np.zeros((self.rank, c), np.float32)

    @property
    def params(self) -> int:
        return adapter_param_count(*self.w0.shape, self.rank)

    def delta(self) -> np.ndarray:
        return self.a if self.rank is None else self.a @ self.b

    def effective_weight(self) -> np.ndarray:
        return self.w0 + self.delta()

    def logits(self, x: np.ndarray) -> np.ndarray:
        return x @ self.effective_weight()

    def predict(self, x: np.ndarray) -> np.ndarray:
        return self.logits(x).argmax(axis=1)

    def state(self) -> tuple[np.ndarray, np.ndarray]:
        return self.a.copy(), self.b.copy()

    def load(self, state: tuple[np.ndarray, np.ndarray]) -> None:
        self.a, self.b = state[0].copy(), state[1].copy()


@dataclass
class TrainResult:
    adapter: Adapter
    train_loss: list[float]
    val_loss: list[float]
    checkpoints: list[tuple[np.ndarray, np.ndarray]]      # one per epoch, like the platform's per-epoch checkpoints
    params: int
    config: dict


def train(w0: np.ndarray, x: np.ndarray, y: np.ndarray, xv: np.ndarray, yv: np.ndarray, *, rank: int | None = 8,
          epochs: int = 8, lr_multiplier: float = 1.0, base_lr: float = 0.02, batch: int = 32, seed: int = 0) -> TrainResult:
    """Fine-tune with Adam. One loss value per epoch for the training and the validation tickets."""
    ad = Adapter(w0, rank, seed)
    rng = np.random.default_rng(seed)
    lr = base_lr * lr_multiplier
    m = [np.zeros_like(ad.a), np.zeros_like(ad.b)]
    v = [np.zeros_like(ad.a), np.zeros_like(ad.b)]
    step = 0
    tl, vl, ck = [], [], []
    for _ in range(epochs):
        order = rng.permutation(len(y))
        for s in range(0, len(y), batch):
            idx = order[s:s + batch]
            p = softmax(ad.logits(x[idx]))
            p[np.arange(len(idx)), y[idx]] -= 1
            gw = x[idx].T @ p / len(idx)                                  # gradient w.r.t. the effective weight
            grads = [gw, np.zeros_like(ad.b)] if rank is None else [gw @ ad.b.T, ad.a.T @ gw]
            step += 1
            for i, (param, g) in enumerate(zip((ad.a, ad.b), grads)):
                if param.size == 0:
                    continue
                m[i] = 0.9 * m[i] + 0.1 * g
                v[i] = 0.999 * v[i] + 0.001 * g * g
                param -= lr * (m[i] / (1 - 0.9 ** step)) / (np.sqrt(v[i] / (1 - 0.999 ** step)) + 1e-8)
        tl.append(cross_entropy(ad.logits(x), y))
        vl.append(cross_entropy(ad.logits(xv), yv))
        ck.append(ad.state())
    return TrainResult(ad, tl, vl, ck, ad.params,
                       {"rank": rank, "epochs": epochs, "lr_multiplier": lr_multiplier, "seed": seed})
