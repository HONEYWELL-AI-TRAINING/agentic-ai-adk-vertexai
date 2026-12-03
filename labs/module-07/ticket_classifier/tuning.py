"""Supervised tuning jobs: the Vertex AI client, a dry run that needs no cloud, and a local job that trains the adapter (guide §5).

    python -m ticket_classifier.tuning launch ticket-classifier-v3 [--epochs 8 --adapter 4 --lr 1.5] [--dry-run]

Only ADC can tune: the Gemini API and AI Studio have no tunable model (guide §3.2). ``dry_run`` builds the exact request the
SDK would send, prints it and stops, so the config can be reviewed (and unit-tested) without a project, a bucket or quota.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import dataclass, field

import numpy as np
from google import genai
from google.genai import types

from . import features, lora
from .taxonomy import OUTPUTS, VERSION, ticket_prompt

JOB_FILE = OUTPUTS / "job.json"
ADAPTERS = {1: types.AdapterSize.ADAPTER_SIZE_ONE, 2: types.AdapterSize.ADAPTER_SIZE_TWO, 4: types.AdapterSize.ADAPTER_SIZE_FOUR,
            8: types.AdapterSize.ADAPTER_SIZE_EIGHT, 16: types.AdapterSize.ADAPTER_SIZE_SIXTEEN}
RUNNING = {types.JobState.JOB_STATE_QUEUED, types.JobState.JOB_STATE_PENDING, types.JobState.JOB_STATE_RUNNING}


def tuning_client(api_version: str = "v1beta1") -> genai.Client:
    """Gemini 3 tuning jobs run in the ``us`` or ``eu`` multi-region, not in ``global``."""
    return genai.Client(vertexai=True, location=os.environ.get("TUNING_LOCATION", "us"),
                        http_options=types.HttpOptions(api_version=api_version))


def build_config(display_name: str, *, bucket: str, technique: str = "sft_adapter", epochs: int | None = None,
                 adapter_size: int | None = None, lr_multiplier: float | None = None) -> types.CreateTuningJobConfig:
    """The job's configuration for one technique. Leave the dials as None for a first job (guide §5.3).

    ``sft_adapter``  supervised tuning that trains an adapter (the Gemini default);
    ``sft_full``     supervised tuning of every weight: the SDK has the mode, but which models accept it is on the supported-models page;
    ``distillation`` a teacher's outputs train the student; needs ``base_teacher_model`` (see ``build_distillation``).
    """
    cfg = dict(tuned_model_display_name=display_name,
               validation_dataset=types.TuningValidationDataset(gcs_uri=f"gs://{bucket}/m07/validation.jsonl"),
               labels={"module": "m07", "taxonomy": VERSION, "technique": technique},   # cost attribution, Module 12
               epoch_count=epochs, adapter_size=ADAPTERS[adapter_size] if adapter_size else None, learning_rate_multiplier=lr_multiplier)
    if technique == "sft_full":
        cfg["tuning_mode"] = types.TuningMode.TUNING_MODE_FULL
        cfg["adapter_size"] = None
    elif technique != "sft_adapter":            # the Gemini default: leave tuning_mode unset, send only what you mean
        raise ValueError(f"unknown technique {technique!r}")
    return types.CreateTuningJobConfig(**cfg)


def build_distillation(display_name: str, *, bucket: str, teacher_model: str) -> types.CreateTuningJobConfig:
    """Distillation: the SDK's own method with a teacher. Check the current documentation for supported pairs (guide §7.2)."""
    return types.CreateTuningJobConfig(
        method=types.TuningMethod.DISTILLATION, base_teacher_model=teacher_model, tuned_model_display_name=display_name,
        validation_dataset=types.TuningValidationDataset(gcs_uri=f"gs://{bucket}/m07/validation.jsonl"),
        labels={"module": "m07", "technique": "distillation"})


def launch(display_name: str, *, technique: str = "sft_adapter", epochs: int | None = None, adapter_size: int | None = None,
           lr_multiplier: float | None = None, dry_run: bool = False) -> types.TuningJob | dict:
    """Start a supervised tuning job, or with ``dry_run`` return the request that would be sent."""
    bucket = os.environ.get("TUNING_BUCKET", "<your-bucket>")
    base = os.environ.get("TUNING_BASE_MODEL", "gemini-3.5-flash-lite")
    config = build_config(display_name, bucket=bucket, technique=technique, epochs=epochs, adapter_size=adapter_size,
                          lr_multiplier=lr_multiplier)
    dataset = types.TuningDataset(gcs_uri=f"gs://{bucket}/m07/train.jsonl")
    if dry_run:
        return {"base_model": base, "training_dataset": dataset.model_dump(exclude_none=True),
                "config": config.model_dump(mode="json", exclude_none=True, exclude={"validation_dataset"})
                | {"validation_dataset": config.validation_dataset.model_dump(exclude_none=True)}}
    client = tuning_client()    # keep a reference: a temporary client is garbage-collected and closed mid-request
    job = client.tunings.tune(base_model=base, training_dataset=dataset, config=config)
    OUTPUTS.mkdir(exist_ok=True)
    JOB_FILE.write_text(json.dumps({"name": job.name, "display_name": display_name, "base_model": base}))
    return job


def wait(name: str, poll_seconds: int = 60) -> types.TuningJob:
    client = tuning_client("v1")
    job = client.tunings.get(name=name)
    while job.state in RUNNING:
        time.sleep(poll_seconds)
        job = client.tunings.get(name=name)
    return job


def summary(job: types.TuningJob) -> dict:
    stats = job.tuning_data_stats.supervised_tuning_data_stats if job.tuning_data_stats else None
    model = job.tuned_model
    return {"state": job.state.name if job.state else None, "model": model.model if model else None,
            "endpoint": model.endpoint if model else None,
            "checkpoints": [(c.checkpoint_id, c.epoch, c.step) for c in (model.checkpoints or [])] if model else [],
            "examples": stats.tuning_dataset_example_count if stats else None,
            "billable_tokens": stats.total_billable_token_count if stats else None}


def pick_checkpoint(job: types.TuningJob, score) -> str:
    """Score every checkpoint on the validation tickets with the task metric, not the loss; the best becomes the default."""
    best = max(job.tuned_model.checkpoints, key=lambda c: score(c.endpoint))
    tuning_client("v1").models.update(model=job.tuned_model.model, config=types.UpdateModelConfig(default_checkpoint_id=best.checkpoint_id))
    return best.checkpoint_id


# --- the local job: the same dials, a real adapter, no cloud -------------------------------------------------------------

@dataclass
class LocalJob:
    """What ``tunings.get`` would show, produced by training the NumPy adapter. ``adapter_size`` is the LoRA rank."""

    display_name: str
    states: list[str] = field(default_factory=lambda: ["JOB_STATE_QUEUED", "JOB_STATE_PENDING", "JOB_STATE_RUNNING", "JOB_STATE_SUCCEEDED"])
    result: lora.TrainResult | None = None
    seconds: float = 0.0

    @property
    def train_loss(self) -> list[float]:
        return self.result.train_loss

    @property
    def val_loss(self) -> list[float]:
        return self.result.val_loss

    def checkpoint_adapter(self, epoch: int) -> lora.Adapter:
        """The adapter as it was after ``epoch`` (1-based): the offline twin of ``tuned_model.checkpoints[i].endpoint``."""
        ad = lora.Adapter(self.result.adapter.w0, self.result.adapter.rank)
        ad.load(self.result.checkpoints[epoch - 1])
        return ad


def prepare(splits: dict[str, list[dict]]) -> dict:
    """Features, labels and the frozen base weights for the local job: build once per notebook."""
    x = {k: features.vectorise([ticket_prompt(t) for t in v]) for k, v in splits.items()}
    y = {k: lora.encode([t["category"] for t in v]) for k, v in splits.items()}
    w0 = lora.pretrain_base(x["train"], [t["category"] for t in splits["train"]])
    return {"x": x, "y": y, "w0": w0}


def launch_local(display_name: str, prepared: dict, *, epochs: int = 5, adapter_size: int | None = 8,
                 lr_multiplier: float = 1.0, seed: int = 0) -> LocalJob:
    """Train the adapter with the platform's three dials: ``epochs``, ``adapter_size`` (rank) and ``lr_multiplier``."""
    t0 = time.perf_counter()
    x, y = prepared["x"], prepared["y"]
    res = lora.train(prepared["w0"], x["train"], y["train"], x["validation"], y["validation"], rank=adapter_size,
                     epochs=epochs, lr_multiplier=lr_multiplier, seed=seed)
    return LocalJob(display_name, result=res, seconds=time.perf_counter() - t0)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("launch")
    p.add_argument("name")
    p.add_argument("--technique", default="sft_adapter", choices=["sft_adapter", "sft_full"])
    p.add_argument("--epochs", type=int)
    p.add_argument("--adapter", type=int, choices=sorted(ADAPTERS))
    p.add_argument("--lr", type=float)
    p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    out = launch(a.name, technique=a.technique, epochs=a.epochs, adapter_size=a.adapter, lr_multiplier=a.lr, dry_run=a.dry_run)
    print(json.dumps(out, indent=2) if a.dry_run else f"launched {out.name}")


if __name__ == "__main__":
    main()
