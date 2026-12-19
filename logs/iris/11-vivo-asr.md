# 11 — Vivo speech recognition
## Linux lab check

- [x] Isolate the reading sheet, CSV and offline benchmark under lab/evaluate/voice. The Windows private folder holds the original sheet and CSV. Public samples use substitute names.
- [x] Run base INT8 with two CPU threads on one synthetic wake clip four times per mode. Auto produced Hey Iris in 2.33 s warm median with 361 MiB peak RSS. Vietnamese produced Hay Iris in 1.21 s with 360 MiB peak RSS. No phone capture or playback was measured.
- [x] Ruff passed for lab/evaluate. Four lab rulebook checks passed. Checked both sets of 30 prompts and scoring for a missing negative, a time change, a wake substitution and an empty prediction.
- [ ] Collect separate Vivo clips and review the critical details before choosing any model. Windows inference and alternative models remain untested.
- [x] Linux synthetic batch trial. Detected 9, 10 and 11 segments in separate fixtures. Batch 3 wrote q21 through q30 and automatically scored four development clips. Six held-out clips stayed separate. Human boundaries remain unverified.
