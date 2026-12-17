# Iris 09 verification log

Ticket: [09 — Warn before editing or deleting events](../../.scratch/iris/issues/09-edit-delete.md)

## 2026-12-18 (Asia/Saigon)

- Added `edit_event` and `delete_event` with exact source/ID selection, a fresh event snapshot, and a stale-target guard. Local calendar edits update only the chosen row; deletions rewrite the local ICS mirror. Google requests use `If-Match` with the event ETag and suppress attendee updates.
- Voice proposals include a red warning payload. The phone page displays and speaks the warning before the assistant confirmation prompt. The admin page can show the pending warning. Delete requires a stronger phrase (`yes delete it` / `xác nhận xóa`); a plain `yes` does not delete.
- Edit/delete voice actions default off. `/connect google` remains read-only; `/connect google-write` opens a separate consent flow and token file. No live account was opened, and no Google event was changed or deleted.
- Direct registry calls cannot supply the internal `_confirmed` flag; deterministic evals verify they leave both local events untouched. Only the pending-action confirmation branch sets it.
- `uv run pytest evals/deterministic/test_calendar_event_actions.py evals/deterministic/test_voice_actions.py evals/deterministic/test_iris_voice.py evals/deterministic/test_iris_speech.py evals/deterministic/test_gcal_oauth.py evals/deterministic/test_google_calendar.py evals/deterministic/test_connect_command.py evals/deterministic/hosted/test_route_contract.py evals/deterministic/test_dashboard_routes.py -q` — pass, 83 passed.
- `uv run ruff check waku/gateway/voice_actions.py waku/ops/dashboard.py waku/tools/calendar.py waku/tools/google_calendar.py waku/tools/registry.py waku/tools/__init__.py waku/connect.py evals/deterministic/test_calendar_event_actions.py evals/deterministic/test_voice_actions.py evals/deterministic/test_iris_voice.py evals/deterministic/test_gcal_oauth.py evals/deterministic/test_google_calendar.py evals/deterministic/test_connect_command.py evals/deterministic/hosted/test_route_contract.py evals/deterministic/test_dashboard_routes.py` — pass.
- Isolated dashboard check with temporary `WAKU_HOME`: all three action permissions saved, and edit/delete values remained on after page reload — pass. The user's `.waku` home was not changed.
- `node --check` for `iris.js`, `iris-handsfree.js` and `iris-admin.js` — pass.
- `PYTHONUTF8=1 uv run pytest evals/deterministic -q` — blocked at collection: hosted JWT extra (`jwt`) is absent and `os.geteuid` is unavailable on Windows. Two optional MCP evals skip. No full-suite results are claimed.
- Static/design subset with UTF-8 mode — 58 passed, one `test_copied_files_match_source` failure because `waku/ops/static/design/tokens.css` does not match its recorded source hash. Copied design files were left untouched per repository rule.
- Android spoken warning, phone display, real Google read/edit/delete, authenticated HTTPS and Linux resource checks — not run; no phone/Linux runtime or connected test calendar is available in this workspace.
