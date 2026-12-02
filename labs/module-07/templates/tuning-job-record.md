# Tuning job record

One record per job, kept next to `outputs/tuned_models.jsonl`. A model version without a record cannot be reproduced or audited.

| Field | Value |
| ----- | ----- |
| Job name / display name | |
| Date · who launched it | |
| Base model · location | e.g. gemini-3.5-flash-lite · us |
| Technique | supervised, adapter · supervised, full · distillation |
| Training file (path · examples · sha256 prefix) | |
| Validation file (path · examples) | |
| Hyperparameters | epochs ____ · adapter size ____ · learning-rate multiplier ____ (blank = service default) |
| What changed from the previous job | **one** dial or the data, never both |
| Estimated cost · actual billable tokens | |
| Final train / validation loss · pattern (`diagnose`) | |
| Checkpoint chosen · how (validation accuracy per checkpoint) | |
| Test accuracy (95% interval) · rare-category recall (n) · valid-reply rate | read once |
| Cost per 1,000 tickets · serving location | |
| Verdict (adopt / retune / reject) and the reasons | |
| Endpoint pinned in configuration · fallback (the prompted baseline) | |
