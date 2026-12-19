# Iris 04 verification log

Ticket: [04 — Use Iris with the screen locked](../../.scratch/iris/issues/04-android-background.md)

## 2026-12-18 (Asia/Saigon)

- Hands-free now aborts in-flight transcription and Iris requests on network loss or when listening stops, clears captured audio and the follow-up window, and refuses to speak an aborted response after reconnect. Offline deterministic eval and `node --check` pass. This verifies the stale-request guard in code, not actual Android Wi-Fi recovery.
- Offline stale-request and no-replay guard — deterministic eval passed (`test_handsfree_discards_stale_audio_on_network_change`).
- `adb devices -l` — unavailable: Android Debug Bridge is not installed in this workspace, and no Android device bridge is configured.
- Mobile web vs native, screen lock, idle duration, battery and wake success — blocked: no Android phone/device bridge is available and the repository has no native Android app.
- Wi-Fi drop/recovery, screen lock, wake behavior and stale-audio behavior on the actual phone — not run. No live device audio was sent; Android version-specific restrictions cannot be observed without a device.
- Next action: run this ticket on the user's Android phone after the authenticated HTTPS route is available. Record Android version, lock/idle state, recovery behavior and battery before choosing web or native.
