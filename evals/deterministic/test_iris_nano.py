import base64
import io
import json
import wave

from waku.gateway import iris_nano


def test_nano_opt_in_and_local_pcm(monkeypatch):
    calls = []

    class Local:
        def __init__(self, host, port, timeout):
            assert (host, port) == ("127.0.0.1", 18462)
            assert 0 < timeout <= 20

        def request(self, method, path, body, headers):
            assert (method, path) == ("POST", "/v1/audio/speech")
            calls.append(json.loads(body))

        def getresponse(self):
            return self

        status = 200

        def read(self, limit):
            return bytes([0, 10]) * 2400

        def close(self):
            pass

    monkeypatch.setattr(iris_nano.http.client, "HTTPConnection", Local)
    monkeypatch.delenv("WAKU_IRIS_NANO", raising=False)
    assert iris_nano.render("Xin chào") is None
    monkeypatch.setenv("WAKU_IRIS_NANO", "1")
    assert iris_nano.render("a" * 501) is None
    assert not calls
    audio = iris_nano.render("Xin chào")
    assert calls == [{"voice": "truc_ly", "input": "Xin chào", "response_format": "pcm", "stream": True}]
    with wave.open(io.BytesIO(base64.b64decode(audio))) as wav:
        assert (wav.getframerate(), wav.getnchannels(), wav.getnframes()) == (24000, 1, 2400)
    Local.status = 503
    assert iris_nano.render("Xin chào") is None
    Local.status = 200
    Local.read = lambda self, limit: b"bad"
    assert iris_nano.render("Xin chào") is None

    def offline(*args, **kwargs):
        raise TimeoutError

    monkeypatch.setattr(iris_nano.http.client, "HTTPConnection", offline)
    assert iris_nano.render("Xin chào") is None
