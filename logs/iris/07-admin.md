# Iris 07 verification log

Ticket: [07 — Inspect a voice turn on the dashboard](../../.scratch/iris/issues/07-admin.md)

## 2026-12-18

- Response failures record a voice-source turn with stage and exception class in the Iris conversation — deterministic eval passed.
- Exception detail is excluded from the searchable marker — deterministic eval passed.
- Deterministic dashboard history eval confirms the Iris conversation is tagged `voice` and failure history retains the safe `status`, `stage` and `error_type` fields — pass (`test_dashboard_history_identifies_voice_source_and_safe_failure_status`).
- A scripted local Waku eval persists a successful voice answer and a controlled response failure in the Iris session; the session list exposes its timestamp/source and the failure record exposes its stage — pass. No provider credential or live call is used.
- Trace redaction eval `test_secrets_never_reach_the_trace_file_or_the_page` — pass (1 passed). It writes synthetic authorization/API-key values to a controlled trace fixture and verifies they are absent from the trace and rendered page. No user trace was read.
- Started the dashboard against an isolated temporary `WAKU_HOME` containing only scripted voice rows; dotenv loading was disabled and the only model key was a dummy placeholder. The real dashboard's History menu showed the Iris conversation with a `voice` tag and `2026-12-18 10:05` activity time. Opening it showed the successful reply and the safe `[Iris response failed at response: RuntimeError]` marker — pass. Browser console had no errors. The user's `.waku` home and live provider/calendar were not used.
- A local static preview of the phone page showed the status, greeting, push-to-talk control and hands-free control with the Waku processing note; it exposed no dashboard or admin link. The browser showed the page with the repository styles. Android rendering remains unverified.
- Android status and inspection of a real user trace — not run. Device and authenticated HTTPS route are unavailable.
