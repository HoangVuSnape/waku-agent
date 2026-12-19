"""Linux loopback test for a pre-downloaded VieNeu Rust Q8 release."""

import csv
import http.client
import json
import subprocess
import sys
import time
import wave
from pathlib import Path


def memory(pid):
    status = Path(f"/proc/{pid}/status").read_text().splitlines()
    values = {
        r.split(":")[0]: int(r.split()[1]) for r in status if r.startswith(("VmRSS:", "VmHWM:"))
    }
    return [round(values[k] / 1024, 1) for k in ("VmRSS", "VmHWM")]


def synthesize(text, path):
    conn = http.client.HTTPConnection("127.0.0.1", 18462, timeout=80)
    body = json.dumps({"voice": "truc_ly", "input": text, "response_format": "pcm", "stream": True})
    started = time.monotonic()
    conn.request("POST", "/v1/audio/speech", body, {"Content-Type": "application/json"})
    response = conn.getresponse()
    if response.status != 200:
        raise RuntimeError(response.read(500))
    chunk = response.read(1920)
    first = time.monotonic() - started
    data = chunk + response.read()
    elapsed = time.monotonic() - started
    conn.close()
    if len(data) < 1920 or len(data) % 2 or data.startswith(b"RIFF"):
        raise ValueError("Expected 48 kHz mono signed 16-bit PCM")
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, 48000, 0, "NONE", ""))
        wav.writeframes(data)
    return [round(first, 3), round(elapsed, 3), round(len(data) / 96000, 3)]


def main():
    root = Path(sys.argv[1]).resolve()
    prompts = Path(sys.argv[2]).read_text(encoding="utf8").splitlines()
    out = Path(sys.argv[3]).resolve()
    out.mkdir(mode=0o700)
    with (out / "server.log").open("w") as log:
        start = time.monotonic()
        server = subprocess.Popen(
            [
                str(root / "vieneu"),
                "serve",
                "--model",
                "q8",
                "--host",
                "127.0.0.1",
                "--port",
                "18462",
                "--idle-timeout",
                "20",
            ],
            cwd=root,
            stdout=log,
            stderr=log,
        )
        try:
            for _ in range(200):
                if server.poll() is not None:
                    raise RuntimeError("Server exited")
                try:
                    c = http.client.HTTPConnection("127.0.0.1", 18462, timeout=2)
                    c.request("GET", "/health")
                    if c.getresponse().status == 200:
                        break
                except OSError:
                    time.sleep(0.05)
                finally:
                    c.close()
            else:
                raise RuntimeError("Server not ready")
            print("Health", round(time.monotonic() - start, 3), memory(server.pid), flush=True)
            with (out / "results.csv").open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["id", "first20_s", "total_s", "audio_s", "rss_mib", "peak_mib", "text"])
                for i, text in enumerate(prompts):
                    row = [i, *synthesize(text, out / f"{i:02}.wav"), *memory(server.pid)]
                    w.writerow([*row, text])
                    f.flush()
                    print(row, flush=True)
            time.sleep(26)
            print("Idle", memory(server.pid), flush=True)
        finally:
            server.terminate()
            try:
                server.wait(5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    main()
