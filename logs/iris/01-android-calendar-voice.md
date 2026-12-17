# Iris 01 verification log

Ticket: [01 — Android calendar voice round trip](../../.scratch/iris/issues/01-android-calendar-voice.md)

## 2026-12-17 21:49 Asia/Saigon

- Ruff 0.16.0 check on dashboard and eval files — pass. All checks passed.
- Focused deterministic evals for Iris voice, dashboard routes, static assets and conversation lists — pass. 20 passed.
- Calendar read evals distinguish successful event rows, a confirmed empty Google result and Google failure; a failed read is not reported as an empty calendar — pass (`evals/deterministic/test_list_events.py`).
- Added a Caddy example with internal TLS, Basic Auth and a route allowlist that forwards only the Iris page, speech endpoints and required static assets. Static contract eval passes. Caddy is not installed here; the config was not validated or started on the Linux host, and Android CA/auth behavior is not verified.
- Node JavaScript syntax check — pass.
- Project Engine memory validator — pass. 38 skills, links and memory validated.
- Full deterministic eval collection — blocked on this Windows host. Collection lacks hosted optional dependencies, POSIX geteuid is unavailable, and an existing static-composer import decodes UTF-8 as cp1252. The project status says Windows is not in CI. Focused affected evals pass.
- Android microphone, real Google Calendar read, HTTPS access, audio playback, Linux latency, RAM and swap — not run. No Android or Linux device is connected to this workspace. Android microphone access requires an authenticated HTTPS route to Waku.

## 2026-12-18

- Both Iris pages now load the local Waku design fonts; the authenticated Caddy allowlist includes the font stylesheet and local font files. The focused static contract eval verifies these assets remain reachable through the phone route — 2 passed. The Linux Caddy configuration and Android rendering are still unverified.
