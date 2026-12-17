# Iris 03 verification log

Ticket: [03 — Ask a follow-up without repeating the wake word](../../.scratch/iris/issues/03-follow-up.md)

## 2026-12-18

- The mobile listener keeps an eight-second candidate window after wake or reply — implemented.
- Explicit stop phrases clear the follow-up window — deterministic eval passed.
- Restoring the dedicated Iris session reloads its prior user/assistant turn for follow-up context. Offline eval verifies the eight-second expiry and requires a new wake phrase after expiration.
- Focused Iris and dashboard-route evals — pass. 15 passed.
- Ruff and JavaScript syntax checks — pass.
- Android timing, contextual calendar question, stop phrase recognition and return to standby — not run. Requires phone and authenticated HTTPS access.
