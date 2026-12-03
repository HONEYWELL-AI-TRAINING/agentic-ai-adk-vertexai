# `prompts/`

The Diagnostics specialist's instruction, as files under version control: **the prompt is code**.

| File | What it is |
| ---- | ---------- |
| `diagnostics.v1.txt` | What production runs today. A test checks it is identical to `DIAGNOSTICS_INSTRUCTION` in `labs/module-09/incident_team/team.py` |
| `diagnostics.v2-clearer.txt` | A wording fix: same behaviour, one clearer sentence about citing IDs. The gate should let it through |
| `diagnostics.v3-faster.txt` | A "make it faster and cheaper" edit. It reads well and answers easy questions fine; it tells the model to skip its tools. The gate should block it |

**Offline stand-in.** Without Gemini, `release/candidates.py` decides how a prompt *behaves* by reading it for the
instructions it contains (skip the tools, guess, IDs optional). That is a scripted rule, not a model: it exists so the CI gate
can be built and demonstrated in seconds. With `--system m09` the same gate runs the real Module 9 team on Gemini with the
candidate prompt patched in.
