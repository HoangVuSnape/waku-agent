# Iris 10 verification log

Ticket: [10 — Manage voice permissions from the dashboard](../../.scratch/iris/issues/10-tool-settings.md)

## 2026-12-18 (Asia/Saigon)

- Added the dashboard admin toggle for `create_event`; permissions persist in the configured Waku home. New tools stay outside the voice allowlist. — pass (implementation)
- `uv run pytest evals/deterministic/test_voice_actions.py evals/deterministic/test_iris_voice.py evals/deterministic/test_dashboard_routes.py -q` — pass, 28 passed. Covers disabled write, readers still available, creation proposal gate, newly connected tool denial, saved permission loaded in a fresh Python process, and route contracts.
- `uv run ruff check waku/gateway/voice_actions.py waku/ops/dashboard.py evals/deterministic/test_voice_actions.py evals/deterministic/test_iris_voice.py evals/deterministic/test_dashboard_routes.py` — pass.
- Ran `uv run python -m waku.ops.dashboard` with an isolated temporary `WAKU_HOME`; opened `/iris/admin`, disabled event creation, saved, and reloaded — pass. The status returned to “saved” and the checkbox remained off. The user's `.waku` home was not changed.
