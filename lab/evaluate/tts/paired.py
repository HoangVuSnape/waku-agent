"""Linux voice lab. Replay local clips with fixed replies, without invoking an agent."""

import argparse
import http.client
import itertools
import json
import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from measure import synthesize

CLOCK = time.perf_counter
CLIPS = (1, 2, 3, 4, 5, 6, 8, 10, 19, 21)
REPLIES = (
    "Chào anh Vũ, anh cần gì không?",
    "Hôm nay anh có hai cuộc họp.",
    "Anh có sprint planning lúc 9 giờ sáng.",
    "Ngày mai anh chưa có lịch hẹn.",
    "Anh muốn hỏi cuộc họp nào?",
    "Vâng, em dừng nghe nhé.",
    "Buổi sprint planning của anh vừa đổi giờ.",
    "Anh có buổi review SQL lúc 14 giờ 30.",
    "Anh xác nhận lại giúp em nhé.",
    "Em chưa thay đổi lịch.",
)


def fields(path):
    return {
        s[0].rstrip(":"): int(s[1])
        for line in Path(path).read_text().splitlines()
        if len(s := line.split()) > 1 and s[1].isdigit()
    }


def sample(pid):
    ticks = list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
    mem = fields("/proc/meminfo")
    vm = fields("/proc/vmstat")
    rss = [fields(f"/proc/{i}/status").get("VmRSS", 0) / 1024 for i in (os.getpid(), pid)]
    return [
        CLOCK(),
        sum(ticks),
        ticks[3] + ticks[4],
        mem["MemAvailable"] / 1024,
        vm["pswpin"],
        vm["pswpout"],
        *rss,
    ]


def stats(samples):
    a, b = samples[0], samples[-1]

    def busy(x, y):
        return round(100 * (1 - (y[2] - x[2]) / max(1, y[1] - x[1])), 1)

    return {
        "cpu_pct": busy(a, b),
        "peak_cpu_pct": max(busy(x, y) for x, y in itertools.pairwise(samples)),
        "min_available": round(min(s[3] for s in samples)),
        "peak_pair": round(max(s[6] + s[7] for s in samples)),
        "swap_in_pages": b[4] - a[4],
        "swap_out_pages": b[5] - a[5],
    }


def run(server, folder, out, language):
    samples = [sample(server.pid)]
    stop = threading.Event()

    def monitor():
        while not stop.wait(0.25):
            samples.append(sample(server.pid))

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()
    from faster_whisper import WhisperModel

    t = CLOCK()
    model = WhisperModel(
        "base", device="cpu", compute_type="int8", cpu_threads=2, local_files_only=True
    )
    print("Whisper load", round(CLOCK() - t, 3), "available", round(samples[0][3]), flush=True)

    def listen(i):
        start = CLOCK()
        segments, _ = model.transcribe(str(folder / f"q{i}.wav"), language=language, beam_size=5)
        heard = " ".join(s.text for s in segments).strip()
        return round(CLOCK() - start, 3), heard

    try:
        with ThreadPoolExecutor(1) as pool, (out / "timing.jsonl").open("x") as f:
            for phase, indices in [("serial", range(len(CLIPS))), ("overlap", [2, 3, 4, 7])]:
                offset = len(samples) - 1
                for j in indices:
                    i = CLIPS[j]
                    path = out / f"{phase}-{i}.wav"
                    start = CLOCK()
                    if phase == "serial":
                        asr, heard = listen(i)
                        tts, _full, duration = synthesize(REPLIES[j], path, 24000)
                    else:
                        future = pool.submit(synthesize, REPLIES[j], path, 24000)
                        asr, heard = listen(i)
                        tts, _full, duration = future.result()
                    row = {
                        "phase": phase,
                        "id": i,
                        "asr": asr,
                        "tts": tts,
                        "audio": duration,
                        "elapsed": round(CLOCK() - start, 3),
                        "transcript": heard,
                    }
                    print(json.dumps(row, ensure_ascii=False), file=f, flush=True)
                    print(phase, i, asr, tts, row["elapsed"], flush=True)
                print(phase, stats(samples[offset:]), flush=True)
    finally:
        stop.set()
        thread.join()
        print("overall", stats(samples), flush=True)
        (out / "samples.json").write_text(json.dumps(samples))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("folder", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--vi", action="store_true")
    args = cli.parse_args()
    args.out.mkdir(mode=0o700)
    with (args.out / "nano.log").open("w") as log:
        server = subprocess.Popen(
            [
                "./vieneu",
                "serve",
                "--model",
                "nano",
                "--host",
                "127.0.0.1",
                "--port",
                "18462",
                "--idle-timeout",
                "20",
            ],
            cwd=args.root,
            stdout=log,
            stderr=log,
        )
        try:
            for _ in range(300):
                if server.poll() is not None:
                    raise RuntimeError("Nano stopped")
                c = http.client.HTTPConnection("127.0.0.1", 18462, timeout=2)
                try:
                    c.request("GET", "/health")
                    if c.getresponse().status == 200:
                        break
                except OSError:
                    time.sleep(0.1)
                finally:
                    c.close()
            else:
                raise RuntimeError("Nano is not ready")
            run(server, args.folder, args.out, "vi" if args.vi else None)
        finally:
            server.terminate()
            try:
                server.wait(5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    main()
