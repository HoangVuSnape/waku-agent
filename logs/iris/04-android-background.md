# Iris 04 verification log

Ticket: [04 — Use Iris with the screen locked](../../.scratch/iris/issues/04-android-background.md)

## 2026-12-18 (Asia/Saigon)

- Read `waku/ops/static/iris-handsfree.js`: captured audio is cleared before each request; failed requests are reported and are not automatically queued or replayed. This is a code inspection, not an Android network recovery test.
- Mobile web vs native, screen lock, idle duration, battery and wake success — blocked: no Android phone/device bridge is available and the repository has no native Android app.
- Wi-Fi drop/recovery and stale-audio behavior on the actual phone — not run. No live device audio was sent.
- Next action: run this ticket on the user's Android phone after the authenticated HTTPS route is available. Record Android version, lock/idle state, recovery behavior and battery before choosing web or native.
