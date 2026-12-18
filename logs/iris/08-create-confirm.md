# Iris 08 verification log

Ticket: [08 — Create a calendar event after confirmation](../../.scratch/iris/issues/08-create-confirm.md)

## 2026-12-18

- Voice tools hide unapproved writes and return a proposal for create_event without calling its write function — deterministic eval passed.
- An explicit short confirmation executes the stored arguments once — deterministic eval passed.
- An explicit cancellation clears the proposal without invoking the writer — deterministic eval passed.
- An expired confirmation window cannot authorize a write — implemented as a 120-second server expiry and an eight-second client cancellation window.
- A changed event time replaces the pending proposal; the revised time needs a new explicit confirmation — deterministic eval passed.
- The local controlled calendar creates one matching row and makes duplicate writes idempotent — deterministic eval passed.
- Failed Google sync no longer returns an `Event created` success string; it reports that only the local copy was saved — deterministic eval passed.
- `uv run pytest evals/deterministic/test_calendar_event_actions.py evals/deterministic/test_voice_actions.py evals/deterministic/test_iris_voice.py evals/deterministic/test_iris_speech.py evals/deterministic/test_gcal_oauth.py evals/deterministic/test_google_calendar.py evals/deterministic/test_connect_command.py evals/deterministic/hosted/test_route_contract.py evals/deterministic/test_dashboard_routes.py -q` — pass, 83 passed.
- `uv run ruff check waku/gateway/voice_actions.py waku/ops/dashboard.py waku/tools/calendar.py waku/tools/google_calendar.py waku/tools/registry.py waku/tools/__init__.py waku/connect.py evals/deterministic/test_calendar_event_actions.py evals/deterministic/test_voice_actions.py evals/deterministic/test_iris_voice.py evals/deterministic/test_gcal_oauth.py evals/deterministic/test_google_calendar.py evals/deterministic/test_connect_command.py evals/deterministic/hosted/test_route_contract.py evals/deterministic/test_dashboard_routes.py` — pass.
- Before the user approved a test event, no live Google write was run. Android device is not attached.
- 2026-12-18 20:35 Asia/Saigon — `uv run pytest evals/deterministic/test_voice_actions.py evals/deterministic/test_iris_voice.py evals/deterministic/test_iris_speech.py evals/deterministic/test_iris_gateway_config.py evals/deterministic/test_google_calendar.py evals/deterministic/test_gcal_oauth.py evals/deterministic/test_dashboard_routes.py evals/deterministic/test_connect_command.py evals/deterministic/test_calendar_event_actions.py -q` — pass, 101 passed. `uv run ruff check` on the affected Waku and eval modules — pass. `.agents/Validate.ps1` — pass, 38 skills/engine links/memory validated. The live-calendar and Android acceptance criteria remain open.

## 2026-12-18 — user-approved Google write test

- The user completed the separate `/connect google-write` consent using the existing `.waku/credentials.json` OAuth client. Waku saved `.waku/google-write-token.json`; the previous read token remained in place.
- Transferred only `google-write-token.json` to Linux `~/.waku/` over SFTP using the already trusted SSH host key. Local and remote SHA-256 matched; remote permissions are `600`.
- The user approved creating and keeping one 15-minute event tomorrow titled `Iris write permission test`. On Linux, selected the first free slot, 2026-12-19 10:00–10:15 Asia/Ho_Chi_Minh. Created it through the separate write-scoped Calendar service with no attendees and `sendUpdates=none`; fetched it back by returned ID and verified title and exact start/end. No other event was changed.
- This verifies Google consent, token transfer, API write and read-back. The real Iris conversation that stages the proposal, reads it back and waits for confirmation has not yet been run. Android voice acceptance also remains open.
