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
- Downloaded the official Caddy Windows binary to the system temp directory (v2.11.9); no repository dependency or file was added.
- `caddy adapt --config deploy/iris/Caddyfile.example --adapter caddyfile --pretty --validate` — pass. Validation used a localhost host, a temporary review-only user and a generated dummy password hash. Caddy parsed and provisioned the internal TLS and Basic Auth configuration. No listener was started and no real credential was used.
- Loopback smoke test with a temporary synthetic upstream — pass: unauthenticated `/iris` returned 401; authenticated `/iris` reached the upstream; authenticated `/iris/admin` and `/api/data` returned 404. Caddy and the upstream were stopped after the probe; all generated files stayed under the OS temp directory.
- The full WSL run exposed three dashboard event/report evals failing because regular dashboard turns accessed optional Iris session/tool state. `chat_stream` now switches sessions only for an explicit Iris session and wraps tools only for voice; the three regression evals and 67 related dashboard/research/Iris tests pass after the fix.
- Post-fix full deterministic suite in a clean WSL/Linux Python 3.12 checkout: 3,171 passed, 215 skipped, 21 failed. The same 21 failures in hosted autodeploy/install and turn-eval tests reproduced on PR base `4b69b321`; they are baseline failures in this environment, not introduced by the Iris branch.
- Linux deployment, home-network reachability, Android certificate trust/authentication, and denial of dashboard/admin routes over the live phone URL remain unverified.

## 2026-12-18 20:35 Asia/Saigon

- Environment preflight from the current Windows workspace — blocked: WSL Ubuntu is available, but `credentials.json` is absent from the default Waku credential locations checked (current `WAKU_HOME` is unset; the default WSL home has no file). Docker and Android Debug Bridge are not installed or available on PATH. No credential contents or runtime data were read. This workspace cannot perform the live Calendar or Android acceptance.

## 2026-12-18 — Linux continuation

- Corrected the earlier preflight: the user's Windows Waku home is the repository `.waku/`, and SSH settings are in the project `.env`. The earlier check only covered default locations. After separate explicit approval, copied `.waku/credentials.json` and `.waku/token.json` to the Linux `~/.waku/`; both file checksums matched and permissions are `600`. No other runtime data was copied.
- Updated Linux checkout to `codex/iris-milestone-one` at `ab99c26`; installed the existing `gcal`, `voice` and `dev` extras with the lockfile unchanged.
- Remote focused Iris/calendar/OAuth/dashboard/voice eval set — pass: 108 passed. `ruff check waku evals scripts hosted` — pass.
- Read-only live Google Calendar probe on Linux — pass using the legacy `token.json` read fallback. Aggregate only: 4 events in the queried 10-day window, 1 today and 3 in the next seven days. Event titles and times were omitted; nothing was created, edited or deleted.
- Linux has no copied LLM API key or separate Google write token. No LLM turn, write-consent flow, or Calendar mutation was attempted. Android is not connected.
- Still open: identify the known trip event by date/time without changing it; run the authenticated Caddy phone route on Linux; verify dashboard/Iris session and shared-memory behavior; measure Linux voice latency, RAM and swap; complete Android audio/wake/follow-up acceptance.

## Android phone trial preparation

- Started Waku on Linux loopback and Caddy v2.11.9 on the Linux Wi-Fi interface at port 8443. Used the repo's Iris route allowlist, an internal CA and a separate trial login. The Caddy release archive passed its official SHA-512 checksum check.
- On Linux, verified authenticated requests to `/iris` and its main JavaScript returned 200. Unauthenticated `/iris` returned 401. With authentication, `/iris/admin` and `/api/data` returned 404. From Windows, a request that trusted the exported public CA also reached the login challenge.
- Exported the public CA certificate and the separate trial password to the Windows user's Iris-Android folder. Android certificate installation, microphone permission and the real spoken Calendar turn remain open.

## Phone status and retry

- A phone-page screenshot showed the push-to-talk button processing while the hands-free listener displayed its idle status. Both modes used the same status line. Pressing the talk button now pauses hands-free listening and gives the manual turn control of the status line.
- The page displays recognition, Waku response and playback as separate stages. The client stops waiting after 30 seconds for recognition or 60 seconds for the Waku reply and makes the retry button available. A timed-out request is never submitted again automatically.
- Offline phone UI eval reproduced the status conflict before the fix, then verified stage labels, abort signals and retry controls with simulated timeouts. Focused Iris voice and speech evals: 38 passed.

## Real Calendar question through the Iris routes

- On 2026-12-18 Asia/Saigon, sent a short synthesized English WAV through the same authenticated HTTPS `POST /api/voice` used by the phone. First attempt took 2.67 seconds and recognized “write” as “Wright.” Second attempt took 3.0 seconds and correctly returned “What time is the test event on my calendar on December 19th?” This exercised Linux Whisper and the phone ingress with a synthetic sample. The Android microphone still needs direct verification.
- Independently verified the approved test event starts at 10:00 Asia/Ho_Chi_Minh on 2026-12-19 in real Google Calendar. Sent only the second transcript to `POST /api/iris/stream`. It returned HTTP 200 without a terminal event or answer. The selected provider is Anthropic, with no model API key configured on Linux. Dashboard history for `iris` had zero messages before and after the probe, and the conversation list did not contain Iris.
- Dashboard answered on Linux loopback port 7777. A temporary SSH tunnel to Windows loopback port 17777 also returned 200. The phone HTTPS port remains 8443.

## Calendar retest with the Windows model configuration

- Copied the selected model settings and the active provider key from the Windows project config to the Linux Waku home config with mode 600. Restarted the trial dashboard to load them and confirmed it selected the same OpenAI-compatible provider. The other environment settings and runtime data were not transferred.
- Submitted a synthesized read-only Calendar question through authenticated phone HTTPS. Linux Whisper returned the correct transcript in 10.56 seconds after the restart. The Waku stream finished in 22.77 seconds with the correct test event and start time, 10:00 on 2026-12-19 (+07).
- The dashboard conversation list showed the Iris thread. Its history showed the matching transcript and assistant reply with a successful `list_events` tool receipt. The dashboard selection ID differed before and after the first turn after startup, so the selected-dashboard-conversation acceptance remains open. Android microphone and speaker playback were not part of this probe.

## Hearing an Iris reply

- The phone page now keeps the reply visible when playback fails and offers a replay button for ordinary replies. Playback reports when the browser blocks it or cannot find a usable voice. Replay uses the already prepared speech when available.
- The calendar test event name is sent to the English voice when it appears inside a Vietnamese reply. This changes speech output only. In the user's spoken question, Whisper misheard the English event name, which remains a separate recognition issue.
- The offline phone UI eval simulates automatic playback being blocked, then checks that replay succeeds and plays the Vietnamese and English segments in order. Actual speaker output still requires a device listening check.
- The user subsequently confirmed hearing Iris speak and reported that Iris inferred the correct answer. This confirms audible playback on their test page. Device model, Android Wi-Fi acceptance and pronunciation scores were not recorded for that turn.

## Tailscale Serve preparation

- The user chose to join Vivo with a second Gmail account as a tailnet Member and requested access to Iris from mobile data.
- Prepared a separate Caddy proxy on Linux loopback port 17878 for Serve. The existing trial login is required. Authenticated Iris and its JavaScript returned 200. Dashboard, admin, session and data paths and the tested encoded path variants returned 404. Unauthenticated Iris returned 401.
- The Linux Serve command reported that Serve was not enabled on the tailnet and displayed its admin authorization link. No Serve listener was created. Activation and end-to-end testing over mobile data remain open.
- After the user enabled HTTPS, started persistent Tailscale Serve on Linux for the Iris-only loopback proxy. Adjusted the proxy to accept the HTTPS hostname passed by Serve while binding only to loopback, then verified the actual Serve endpoint using the public trust store. Iris and its JavaScript returned 200 with the trial login and unauthenticated Iris returned 401. Root, admin, session/data and tested encoded paths returned 404. Serve reports tailnet-only access and no Funnel. Vivo member access and microphone/playback over mobile data remain open.
- Vivo reached Iris and submitted a spoken Calendar question. The response failed with a model gateway 404. Linux reproduced the inactive credential error with `gpt-5.5`, verified ordinary completions and tool calls on the configured `dev_free` model, and selected it temporarily on the Linux dashboard. A fresh read-only question sent through Serve returned the correct count for an independently verified Google Calendar day. Dashboard history retained the transcript and reply with `list_events` marked successful. Playback on Vivo after the model change still needs confirmation.
- Windows SSH connectivity check: the Linux Wi-Fi address returned a valid SSH banner on port 22. The Tailscale address timed out while the Windows Tailscale client reported Stopped.

## Phone latency baseline

- Warm speech recognition for a 4.26-second synthetic sample took 2.9–3.2 seconds over either Windows-to-Linux route. The first measured request via Serve took 8.16 seconds. A verified Calendar turn took 11.13 seconds with two model rounds and roughly 0.70 seconds from model tool request to Calendar result. Faster replies without a Calendar tool call are excluded from the Calendar baseline.
- Three independent Google reads took 0.54–1.59 seconds. Speech preparation took 0.11–0.14 seconds, excluding playback on the device. Vivo ping reported direct paths in three probes at 148–403 ms. A Singapore relay was listed as preferred but not observed in these probes.
- Reducing the audio fixture to 16 kHz reduced its payload from 409 kB to 136 kB with the same transcript in this sample. Beam 1 saved 0.12 seconds at the median on this sample and changed its transcript on every repeat. No production settings changed during the performance probes.
- The next measurements and experiment order are in the [Iris latency plan](../../.scratch/iris/performance.md). Cellular first-audio latency remains an Android device check.
- Two further fresh Calendar tests took 28.14 s and 5.06 s, both with a successful tool call. The slow test trace showed Calendar call time of 643 ms and the final loop model response at 17.72 s. A memory consolidation model call then finished at 26.78 s, followed by receipt and turn completion at 27.95 s. The browser currently waits for the terminal event before initiating playback, so post-answer bookkeeping delays audible output.

## Iris day summaries and early playback

- The Iris web client can start speech from the persisted voice_reply event. The worker retains the agent lock through consolidation and receipt recording. A follow-up can still wait for that lock.
- Focused pytest (Iris and turn receipts) passed 61 on Windows, 57 with 4 skipped on Linux. Ruff passed for the changed Python files. The browser harness rejects waiting for another stream read after the answer.
- Three read-only requests over Serve for today's schedule returned voice_reply at 2.360, 0.765 and 0.766 s. All three stored Google rows and included the known test event in the answer. Each had zero loop iterations. A specific-date control used two iterations and returned voice_reply at 5.469 s.
- The synthetic recognition sample took 6.047 s cold and 3.046 s warm at 48 kHz. Two 16 kHz runs took 2.891 and 2.875 s. Production audio remains unchanged pending bilingual checks. Device send-to-speech onset still needs Wi-Fi and cellular tests.

## Vivo latency investigation

- The original four Iris turns spent 17.238, 3.495, 1.580 and 81.057 seconds in the server before persistence. Three recognition variants missed direct day reads. The final gate and model took 3.389 and 77.669 seconds. The first turn also had two upstream 400 responses.
- Same synthetic prompt through 9Router at 2048 tokens, two trials per model. Groq GPT OSS 20B took 1.16 and 0.67 seconds and returned both answers. OpenRouter Nemotron 3.5 Lightning free took 26.12 and 28.70 seconds, one truncated. This compares model routes, not networks alone.
- Trial process sets WAKU_IRIS_MODEL=groq/openai/gpt-oss-20b for classic Iris gate, loop and consolidation. Unset to restore defaults. A prior run spent 47 seconds waiting for consolidation after a direct answer. The next observed consolidation used Groq and the terminal event arrived 2.31 seconds after voice_reply.
- Three exact read-only ASR aliases and one ambiguous time follow-up were replayed over Serve. Response-ready times were 1.782, 0.781, 0.969 and 0.203 seconds. The fourth requests clarification. Replays append to Iris history. Device speech onset and recognition accuracy for new speakers remain unverified.
- Focused pytest on Windows passed 74 cases. Linux passed 69 with 4 skipped on the first revision after retrying a flaky proxy test, then 6 focused latency cases on the final revision. Ruff passed.
