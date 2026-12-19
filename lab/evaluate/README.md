# Voice experiments

Keep experiments and input files separate from the running assistant.

## The question

Which local recognizer preserves the wake phrase, names, times and negations on identical clips?

## What we connect

The offline reading sheet and CSV feed a standalone CPU benchmark. It never imports Waku, reads calendar data or calls the live voice endpoint.

Verified against: faster-whisper 1.2.1, Linux x86-64, 2026-12-19

## Run it

Use a Python environment with faster-whisper 1.2.1 and a cached base model. Run from the repository root. The lab does not fetch weights.

1. Open [the reading sheet](voice/iris-vivo.html) offline. Record each line separately in the phone recorder. Split a continuous recording before scoring.
2. Create a private folder under voice/private and copy [the reference](voice/asr-reference.csv) into it as asr-reference.csv. Use the matching sheet and reference together. Name files V01.m4a, V02.wav and so on, or supply a filename column. Enter actual_spoken when the speaker differs from the script.
3. Run the following pair using the same folder. On Windows use .venv/Scripts/python.exe in place of .venv/bin/python.

```sh
.venv/bin/python lab/evaluate/voice/benchmark.py lab/evaluate/voice/private --language auto --runs 2
.venv/bin/python lab/evaluate/voice/benchmark.py lab/evaluate/voice/private --language vi --runs 2
```

Pass --model small for cached small weights. Use --split holdout only after choosing settings. Check the clip count before comparing runs. The first transcription is excluded from warm latency. The JSONL files contain private text. Keep them with the recordings. Word and character error rates preserve tones. Review critical fields manually.

## What we found

On an i5-6200U with two CPU threads, four repeats of a single synthetic English wake phrase gave warm medians of 2.33 s for auto and 1.21 s for forced Vietnamese. The latter changed one of two words. This smoke test cannot rank models for human speech.

## Video angle

Compare the same clip in both modes and show the effect of changing one word on wake detection.

## Graduation

Keep model choices here until the user reviews results on held-out Vivo clips. Any runtime change needs a separate decision and deterministic coverage.

## Ten answers per recording

Place one or more original recordings in lab/evaluate/voice/private/inbox. Use 1.m4a for V01–V10, 2.m4a for V11–V20 and 3.m4a for V21–V30. Keep the original audio extension. Pause three seconds between answers. Keep the matching asr-reference.csv in private.

```sh
.venv/bin/python lab/evaluate/voice/batch.py lab/evaluate/voice/private
```

Each run creates a fresh clips folder with q1.wav through q30.wav for the supplied batches and a CSV with offsets. A count other than ten blocks scoring. Check the boundaries even when counts match, especially if a speaker paused or repeated a sentence. Use --split-only for review. Default scoring excludes V25–V30.

## Linux voice synthesis

Use the Linux x86-64 [VieNeu Rust v0.2.1 release](https://github.com/vuisme/VieNeu-TTS-Rust/releases/tag/v0.2.1). Extract into lab/evaluate/tts/private and run ./vieneu download --model q8 from the extracted directory. Prepare private/prompts.txt with one UTF-8 line per utterance, greeting first. From lab/evaluate/tts, use an unused output directory and a free loopback port 18462.

```sh
RAYON_NUM_THREADS=2 OMP_NUM_THREADS=2 nice -n 10 python3 measure.py private/vieneu-linux-x86_64 private/prompts.txt private/trial1
```

The lab measures time to 20 ms of PCM over loopback and process RSS. Device playback requires a separate listening test. Keep models and generated speech in private.
For Nano, run `./vieneu download --model nano` in the release directory. Repeat the measurement with a fresh output folder and append `--model nano`. Use identical prompts. The script reads 960 bytes at 24 kHz for Nano and 1920 bytes at 48 kHz for Q8 to measure the same 20 ms of PCM.

## Whisper and Nano on one Linux host

Use a private folder containing the numbered WAV clips from the batch step, a cached faster-whisper base model and the Nano release above. From lab/evaluate/tts with the Python voice environment active, run the following command. Repeat with --vi and a different output folder to force Vietnamese.

```sh
RAYON_NUM_THREADS=2 OMP_NUM_THREADS=2 nice -n 10 python paired.py private/vieneu-linux-x86_64 ../voice/private/my-clips private/paired-auto
```

Serial mode transcribes each file before requesting fixed synthetic text for its ID. Add asr and tts from timing.jsonl for the time to the first 20 ms of server PCM. The elapsed field includes the entire response. No agent, calendar, network to the phone or speaker is measured. Overlap runs independent work to measure contention and cannot represent an answer to an unfinished question.

The monitor samples system CPU and available memory at about 250 ms intervals, starting after Nano is ready. Combined RSS sums both process readings and may double count shared pages. Swap counters are system-wide pages. Keep the logs, transcripts and generated clips in the ignored private folder.
