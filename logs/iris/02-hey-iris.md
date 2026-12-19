# Iris 02 verification log

Ticket: [02 — Call Iris without touching Android](../../.scratch/iris/issues/02-hey-iris.md)

## 2026-12-18 09:00 Asia/Saigon

- Deterministic evals cover the configured wake phrase, unrelated speech and a wake-only greeting — pass.
- The offline wake match/non-match criterion is covered; false-activation and miss counts still require phone listening trials.
- Deterministic UI contract check confirms the hands-free control exposes `aria-pressed`, shows the waiting state and stops the microphone track when disabled. Android indicator visibility still needs device review.
- Focused deterministic evals for Iris voice and dashboard routes — pass. 14 passed.
- JavaScript syntax checks for both Iris scripts — pass.
- Ruff check on dashboard and affected evals — pass.
- Static-assets eval collection is blocked on the Windows cp1252 decode of an existing UTF-8 dashboard asset. This is recorded in ticket 01's log.
- Android microphone, false activation rate, wake misses, greeting playback and self-trigger behaviour — not run. Requires the phone and authenticated HTTPS access.
- The user confirmed the first trial can use the foreground mobile-web flow: browser audio is transcribed by Waku, then the wake phrase is matched. This does not satisfy device-side or locked-screen detection; ticket 04 remains separate.
- An isolated browser load exposed a script parse error: the push-to-talk and hands-free classic scripts both declared top-level `correctedSpeech`, so the hands-free listener never registered. Renamed the hands-free binding and added `test_handsfree_script_does_not_redeclare_the_push_to_talk_global`. A fresh browser tab now loads both controls with no console errors, including at a 390 × 844 mobile viewport. Microphone, wake activation and false-positive rates still require Android.
- Transcript-level checks found fuzzy wake matching also activated for “Hey Irish”, “I heard Iris” and “Hey, is this ready?”. Iris now matches only an explicit normalized wake prefix from its configured variants. Eval covers punctuation, the explicit `Hey Irys` variant, similar speech and a wake phrase embedded later in a sentence — pass. Acoustic false activations and misses still require Android.

## Foreground greeting trial

The browser requests wake matching with transcription and speaks the fixed greeting locally. The Node harness covers push-to-talk and hands-free playback without speech preparation. Three synthetic wake probes through Serve matched in 5.17, 2.73 and 2.58 seconds. These timings exclude device playback. Real Vivo wake acceptance remains open.

## Vietnamese wake trial

Linux accepts An An ơi, An An oi and the observed Whisper spelling Anh Anh ơi at the start of a transcript. This last variant can also trigger on actual speech addressed to someone else. Real Vivo acceptance is pending.

Automatic language detection transcribed the short synthetic call as Japanese.
With Vietnamese and a standby hint, Linux Nano to Whisper matched both synthetic
calls and preserved the inline question about tomorrow. No activation on a
standalone calendar question, a quoted name, Anh ơi or Hey Iris. Whisper still
misheard lịch as lực in the standalone control and hallucinated text for Hey Iris.
These probes stopped at wake recognition.

Linux focused suite passed 95 checks and skipped the Node harness, which passed
separately on Windows. Ruff passed. The Serve page returned the configured label
and Chrome with a simulated mobile mic toggled listening on and off.

## Chúc Ly trial

The user replaced An An ơi with Chúc Ly ơi to avoid confusion with anh. Keep the Trúc Ly voice.

Linux Nano to Whisper activated on Chúc Ly ơi alone and before a calendar
question, plus Trúc Ly ơi. No wake on Anh ơi, An An ơi, a quoted name or
a standalone question. Whisper transcribed lịch as lực even in the inline
question. The Serve page and wake endpoint reflected the new phrase.
The mixed spelling Chúc Ly oi missed. Vivo speech remains unverified.
