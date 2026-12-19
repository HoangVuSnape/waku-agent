"""Replay labeled clips on a local CPU. No network, Waku session or tool calls."""

import argparse
import csv
import json
import math
import re
import statistics
import sys
import time
import unicodedata
from pathlib import Path


def normalize(text):
    text = unicodedata.normalize("NFC", text.casefold())
    return " ".join(re.findall(r"[^\W_]+", text))


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        nxt = [i]
        for j, y in enumerate(b, 1):
            nxt.append(min(nxt[-1] + 1, row[j] + 1, row[j - 1] + (x != y)))
        row = nxt
    return row[-1]


def score(reference, prediction):
    a, b = map(normalize, (reference, prediction))
    if not a:
        raise ValueError("Empty reference")
    words = distance(a.split(), b.split())
    chars = distance(a.replace(" ", ""), b.replace(" ", ""))
    return words, len(a.split()), chars, len(a.replace(" ", ""))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path, help="Private folder with asr-reference.csv and clips")
    cli.add_argument("--model", default="base")
    cli.add_argument("--language", choices=["auto", "vi"], default="auto")
    cli.add_argument("--split", choices=["dev", "holdout"], default="dev")
    cli.add_argument("--runs", type=int, default=1)
    args = cli.parse_args()
    if args.runs < 1:
        cli.error("Use at least one run")
    folder = args.folder.resolve()
    with (folder / "asr-reference.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == args.split]
    if not rows or len({r["id"] for r in rows}) != len(rows):
        cli.error("Missing rows or duplicate IDs")
    clips = []
    missing = []
    for row in rows:
        name = row["filename"].strip()
        candidates = (
            [folder / name]
            if name
            else [
                p
                for p in folder.iterdir()
                if p.stem == row["id"]
                and p.suffix.lower() in {".wav", ".m4a", ".mp3", ".ogg", ".webm", ".flac"}
            ]
        )
        if len(candidates) != 1 or not candidates[0].is_file():
            missing.append(row["id"])
            continue
        path = candidates[0].resolve()
        if path.parent != folder or not path.stat().st_size:
            cli.error(f"Invalid file for {row['id']}")
        clips.append((row, path))
    if missing:
        print("Missing or ambiguous:", ", ".join(missing), file=sys.stderr)
    if not clips:
        cli.error("No recordings found")

    import faster_whisper
    from faster_whisper.audio import decode_audio

    started = time.perf_counter()
    model = faster_whisper.WhisperModel(
        args.model, device="cpu", compute_type="int8", cpu_threads=2, local_files_only=True
    )
    load = time.perf_counter() - started
    times, totals = [], [0] * 4
    report = folder / f"results-{time.time_ns()}.jsonl"
    with report.open("x", encoding="utf8") as out:
        for row, path in clips:
            audio = decode_audio(str(path), sampling_rate=16000)
            ref = row["actual_spoken"].strip() or row["script"]
            for run in range(args.runs):
                start = time.perf_counter()
                segments, info = model.transcribe(
                    audio, language=None if args.language == "auto" else "vi", beam_size=5
                )
                text = " ".join(s.text.strip() for s in segments).strip()
                elapsed = time.perf_counter() - start
                times.append(elapsed)
                errors = score(ref, text)
                totals = [a + b for a, b in zip(totals, errors)]
                record = {
                    "id": row["id"],
                    "reference": ref,
                    "prediction": text,
                    "seconds": elapsed,
                    "detected": info.language,
                    "run": run + 1,
                    "model": args.model,
                    "version": faster_whisper.__version__,
                    "language": args.language,
                    "split": args.split,
                    "load_seconds": load,
                    "audio_seconds": len(audio) / 16000,
                    "wer": errors[0] / errors[1],
                    "cer": errors[2] / errors[3],
                    "critical_detail": row.get("critical_detail"),
                    "empty": not text,
                }
                print(json.dumps(record, ensure_ascii=False), file=out, flush=True)
    warm = sorted(times[1:])
    print(
        f"{len(clips)}/{len(rows)} clips, load {load:.2f}s, first {times[0]:.2f}s, "
        f"WER {totals[0] / totals[1]:.1%}, CER {totals[2] / totals[3]:.1%}"
    )
    if warm:
        print(
            f"Warm n={len(warm)} median {statistics.median(warm):.2f}s "
            f"p90 {warm[math.ceil(0.9 * len(warm)) - 1]:.2f}s"
        )
    if sys.platform == "linux":
        import resource

        print(f"Peak RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MiB")
    print(report.name)


if __name__ == "__main__":
    main()
