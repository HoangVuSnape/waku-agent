# Iris 06 verification log

Ticket: [06 — Choose a voice on the Android speaker](../../.scratch/iris/issues/06-voice-comparison.md)

## 2026-12-18

- Reviewed the ten mixed Vietnamese-English prompts and the scoring procedure in `../../.scratch/iris/voice-trial.md`.
- Confirmed the phone page uses the browser's installed speech synthesis voices and chooses a voice by language (`../../waku/ops/static/iris.js`). The available voices depend on the Android browser/device and have not been enumerated on this PC.
- No clean user voice sample is present in the task materials. No cloning model, synthesis, or similarity score was attempted.
- Windows `System.Speech.Synthesis.SpeechSynthesizer.GetInstalledVoices()` found Microsoft Zira (female, `en-US`) plus David and Mark (`en-US`); it found no Vietnamese voice. This is a PC inventory only and does not satisfy the mixed-language Android comparison, so I did not render the ten prompts with these voices.
- Created `.scratch/iris/voice-review-template.csv` from the ten agreed prompts. It contains 20 blank scoring rows (one per prompt and blind candidate A/B), with fields for heard English, missing/added words, word and transition scores, intelligibility, naturalness, similarity, latency, RAM, swap and reviewer decision. Verified CSV parsing reports 20 rows, 10 prompt IDs and both candidate codes.
- No Android device is available in this environment for matched-volume playback or listener review. No latency, RAM, or swap measurements were collected for candidate engines.
- The ten-prompt test and speech-only pronunciation controls are ready from ticket 05; they are not evidence that either candidate voice passed listening review.
- Result: acceptance remains open. Keep this ticket in `Draft` until the clean voice sample is supplied and ticket 05's Android listening work is available. Next: identify a Vietnamese-capable female voice on Android, render both candidate voices for all ten prompts on the same speaker, log per-word and transition scores plus latency/resource measurements, then ask the user to review independently.

## VieNeu Rust CPU trial

- [x] Tested v0.2.1 on Linux i5-6200U with the Trúc Ly preset and Candle Q8. Release archive SHA-256 matched the GitHub asset digest. No cloning or production changes.
- [x] Rendered a greeting and ten mixed-language prompts. Verified 11 non-silent mono WAV files at 48 kHz. Model load 811 ms, health 864 ms, first greeting audio 2.108 s after request. Warm median to 20 ms PCM 1.389 s. Ten warm prompts produced 24.64 s of speech in 33.294 s. Peak RSS 519.1 MiB, idle after unload 27.4 MiB. System swap used moved from 932 to 935 MiB. The server stopped after the trial.
- [ ] Listen for names, acronym pronunciation and transitions on Vivo. This test measured loopback HTTP only. Compare with browser speech and concurrent recognition before any rollout.

## Nano vs Q8 on the same CPU

- [x] VieNeu Rust 0.2.1 on Linux i5-6200U, same Trúc Ly preset name, greeting and ten identical prompts. Compared the previous Q8 trial with one Nano run using the same loopback endpoint and thread environment. Verified 22 non-silent files, matched text and native sample rates.
- [x] Nano at 24 kHz loaded in 2.961 s. Its greeting took 1.388 s after the request. For ten subsequent requests the median time to 20 ms of PCM was 1.488 s. Generating 27.70 s of speech took 15.53 s, a real-time factor of 0.561. Peak RSS was 464.9 MiB and idle RSS after unload was 58.5 MiB. System swap used changed from 935 to 942 MiB.
- [x] Q8 at 48 kHz took 33.294 s for the same ten prompts and had a median onset of 1.389 s. Nano delivered almost all the audio together. Both test servers stopped. No runtime default changed.
- [ ] Compare the two voices by ear on Vivo and time actual playback under concurrent load.

## Whisper Base + Nano Linux replay

- [x] Ten numbered dev clips for each of auto and vi with fixed replies. After the first clip, median ASR plus first 20 ms of PCM was 3.738 s and 2.634 s respectively. The slowest case was 8.127 s and 7.388 s. The separate model loads took 3.434 and 6.344 s for Nano plus 4.277 and 5.119 s for Whisper. The two wake transcripts were wrong in both modes.
- [x] System CPU averaged 59.7% and 62.9% serial, 87.3% and 95.2% during four overlapping clips per mode. Peak sampled combined RSS was 939 MiB. Minimum available memory was 1368 MiB. System swap usage grew from 942 to 1283 MiB. No swap-out was observed in the short overlap phases. Both trial servers exited.
- [ ] Time the actual phone from end of speech through routing and speaker onset. These fixed-response probes bypass the agent, tools and phone. They cannot verify correct replies or sustained load.

## Linux integration, 2026-12-20

- [x] Deployed VieNeu Rust 0.2.1 Nano with Trúc Ly on loopback. Waku opted in via WAKU_IRIS_NANO=1. The greeting matches the lab WAV byte for byte. The live endpoint returned 24 kHz mono audio in 2.91 and 1.95 seconds for two sample replies through Serve. Dashboard, admin and the direct synthesis path returned 404 through Serve.
- [x] Mobile-size Chrome with a simulated microphone, transcript and answer played the real embedded greeting, live Nano reply and replay without page errors. Node exercised browser fallback and replay. Python covered timeout, invalid audio and unavailable service.
- [x] Linux focused pytest passed 93 with 1 skipped. Windows passed 93 with one design-copy hash failure. The Windows CRLF token file matches the expected digest after LF normalization. The Linux copy matches unchanged. Ruff passed.
- [ ] Verify on the physical Vivo. Services use detached processes and require restart after reboot. Start Nano with ~/.local/share/iris-nano/start.sh and retain WAKU_IRIS_NANO=1 when starting Waku.
