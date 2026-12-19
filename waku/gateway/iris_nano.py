"""Opt-in Iris synthesis via the local VieNeu Nano service."""

import base64
import http.client
import io
import json
import os
import threading
import wave

_slot = threading.BoundedSemaphore(1)
_MAX_BYTES = 24000 * 2 * 55


def enabled():
    return os.getenv("WAKU_IRIS_NANO") == "1"


def greeting(home):
    """Embed only the fixed greeting, never a previous conversation."""
    if enabled():
        try:
            path = home / "iris-truc-ly.wav"
            if not path.is_symlink() and path.stat().st_size <= 480000:
                data = path.read_bytes()
                if data.startswith(b"RIFF") and data[8:12] == b"WAVE":
                    return base64.b64encode(data)
        except OSError:
            pass
    return b""


def render(text):
    """Return mono PCM16 in a WAV envelope, or let the browser use its own voices."""
    if not enabled() or not text.strip() or len(text) > 500 or not _slot.acquire(False):
        return None
    try:
        body = json.dumps({"voice": "truc_ly", "input": text,
                           "response_format": "pcm", "stream": True})
        conn = http.client.HTTPConnection("127.0.0.1", 18462, timeout=15)
        try:
            conn.request("POST", "/v1/audio/speech", body, {"Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status != 200:
                return None
            pcm = response.read(_MAX_BYTES + 1)
        finally:
            conn.close()
        if not 960 <= len(pcm) <= _MAX_BYTES or len(pcm) % 2 or pcm.startswith(b"RIFF"):
            return None
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            wav.setparams((1, 2, 24000, 0, "NONE", ""))
            wav.writeframes(pcm)
        return base64.b64encode(output.getvalue()).decode("ascii")
    except (OSError, http.client.HTTPException):
        return None
    finally:
        _slot.release()
