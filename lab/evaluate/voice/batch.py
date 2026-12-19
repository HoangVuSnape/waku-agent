"""Split ten-answer recordings into a fresh benchmark folder, then replay dev clips."""

import argparse
import csv
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from faster_whisper.audio import decode_audio

RATE = 16000


def boundaries(audio):
    # Group active 20 ms frames. Keep 300 ms around each answer.
    size = RATE // 50
    frames = audio[: len(audio) // size * size].reshape(-1, size)
    if not len(frames):
        return []
    rms = np.sqrt(np.mean(frames**2, axis=1))
    threshold = max(0.003, 3 * np.percentile(rms, 15), np.percentile(rms, 95) * 0.04)
    active = np.flatnonzero(rms > threshold)
    if not len(active):
        return []
    groups = np.split(active, np.flatnonzero(np.diff(active) > 75) + 1)
    return [
        (max(0, int(g[0]) - 15) * size, min(len(audio), (int(g[-1]) + 16) * size))
        for g in groups
        if len(g) >= 6
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder", type=Path, help="Private folder containing inbox and reference CSV"
    )
    parser.add_argument("--split-only", action="store_true")
    parser.add_argument("--language", choices=["auto", "vi"], default="auto")
    args = parser.parse_args()
    root = args.folder.resolve()
    inbox = root / "inbox"
    with (root / "asr-reference.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    refs = {row["id"]: row for row in rows}
    if len(refs) != len(rows):
        parser.error("Duplicate reference IDs")
    files = sorted(p for p in inbox.iterdir() if p.is_file() and not p.name.startswith("."))
    if not files or len({p.stem for p in files}) != len(files):
        parser.error("Provide one recording per batch, named 1, 2 or 3 with an audio extension")
    prepared = []
    for path in files:
        if path.stem not in {"1", "2", "3"} or path.is_symlink():
            parser.error(f"Unexpected file {path.name}")
        audio = decode_audio(str(path), sampling_rate=RATE)
        cuts = boundaries(audio)
        print(path.name, [(round(a / RATE, 2), round(b / RATE, 2)) for a, b in cuts], flush=True)
        if len(cuts) != 10:
            parser.error(f"{path.name} has {len(cuts)} segments. Review pauses before scoring.")
        for i, (start, end) in enumerate(cuts, 1):
            n = (int(path.stem) - 1) * 10 + i
            row = refs[f"V{n:02}"].copy()
            row.update(
                filename=f"q{n}.wav", source=path.name, start_s=start / RATE, end_s=end / RATE
            )
            prepared.append((row, audio[start:end]))
    out = Path(tempfile.mkdtemp(prefix="clips-", dir=root))
    with (out / "asr-reference.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(prepared[0][0]))
        writer.writeheader()
        for row, samples in prepared:
            with wave.open(str(out / row["filename"]), "wb") as wav:
                wav.setparams((1, 2, RATE, 0, "NONE", ""))
                wav.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
            writer.writerow(row)
    print(out, flush=True)
    if not args.split_only:
        subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("benchmark.py")),
                str(out),
                "--language",
                args.language,
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
