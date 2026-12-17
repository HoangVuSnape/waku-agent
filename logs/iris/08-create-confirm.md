# Iris 08 verification log

Ticket: [08 — Create a calendar event after confirmation](../../.scratch/iris/issues/08-create-confirm.md)

## 2026-12-18

- Voice tools hide unapproved writes and return a proposal for create_event without calling its write function — deterministic eval passed.
- An explicit short confirmation executes the stored arguments once — deterministic eval passed.
- An explicit cancellation clears the proposal without invoking the writer — deterministic eval passed.
- An expired confirmation window cannot authorize a write — implemented as a 120-second server expiry and an eight-second client cancellation window.
- Ruff and focused voice action evals — pass. 14 passed.
- Controlled calendar fixture and real Google Calendar write — not run in this environment.
