# Iris 05 verification log

Ticket: [05 — Correct English terms inside Vietnamese replies](../../.scratch/iris/issues/05-bilingual.md)

## 2026-12-18

- Deterministic speech segmentation preserves the input text and marks known English work terms — pass. The ten trial prompts now have an offline eval for exact text preservation and expected English segments; five focused speech evals pass.
- The ticket's deterministic pronunciation-text transformation criterion is complete; listening tests and pronunciation corrections remain open pending Android review.
- Dashboard route and Iris session evals — pass. 19 passed in the earlier run.
- Ruff and JavaScript syntax checks — pass.
- Voice comparison, installed Android language voices, 10-prompt listening test and user review — not run. Requires Android audio playback and the user's hearing review.
