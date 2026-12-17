from types import SimpleNamespace

from waku.ops import dashboard


def test_iris_turn_uses_its_own_session_and_voice_source(monkeypatch):
    active = {"id": "dashboard-current"}
    switched = []

    class Session:
        @property
        def session_id(self):
            return active["id"]

        def switch(self, session_id):
            active["id"] = session_id
            switched.append(session_id)

    class Agent:
        session = Session()
        settings = SimpleNamespace(model="model", small_model="small")

        def respond(self, message, *, observer, source, stream):
            assert message == "Hôm nay có lịch gì?"
            assert source == "voice"
            assert stream is True
            observer("route", {"target": "full_agent"})
            return SimpleNamespace(reply="Anh có một cuộc họp.", tool_calls=[], iterations=1)

    monkeypatch.setattr(dashboard, "get_agent", Agent)
    events = []
    dashboard.chat_stream("Hôm nay có lịch gì?", lambda kind, event: events.append((kind, event)),
                          session_id="iris", source="voice")

    assert switched == ["iris", "dashboard-current"]
    assert active["id"] == "dashboard-current"
    assert events[-1][1]["reply"] == "Anh có một cuộc họp."


def test_wake_phrase_matches_and_removes_prefix(monkeypatch):
    monkeypatch.setenv("WAKU_WAKE_WORD", "hey iris,hey irys")
    assert dashboard.iris_wake_result("Hey Iris, hôm nay anh có lịch gì?") == {
        "matched": True, "message": "hôm nay anh có lịch gì?", "stop": False
    }


def test_unrelated_speech_does_not_activate_iris(monkeypatch):
    monkeypatch.setenv("WAKU_WAKE_WORD", "hey iris")
    assert dashboard.iris_wake_result("Hôm nay trời đẹp quá") == {
        "matched": False, "message": "", "stop": False
    }


def test_wake_phrase_without_command_requests_greeting(monkeypatch):
    monkeypatch.setenv("WAKU_WAKE_WORD", "hey iris")
    assert dashboard.iris_wake_result("Hey Iris!") == {
        "matched": True, "message": "", "stop": False
    }


def test_stop_phrase_closes_followup_window(monkeypatch):
    monkeypatch.setenv("WAKU_WAKE_WORD", "hey iris")
    assert dashboard.iris_wake_result("Cảm ơn em") == {
        "matched": False, "message": "", "stop": True
    }


def test_voice_failure_is_searchable_in_iris_history(monkeypatch):
    saved = []

    class Memory:
        def log_chat(self, *args, **kwargs):
            saved.append((args, kwargs))

    monkeypatch.setattr(
        dashboard, "get_agent", lambda: SimpleNamespace(memory=Memory())
    )
    dashboard.record_iris_failure("Hôm nay có lịch gì?", "response", RuntimeError("private detail"))
    args, kwargs = saved[0]
    assert args[0] == "Hôm nay có lịch gì?"
    assert "RuntimeError" in args[1]
    assert "private detail" not in args[1]
    assert kwargs["session_id"] == "iris"
    assert kwargs["source"] == "voice"
    assert kwargs["meta"] == {
        "status": "error", "stage": "response", "error_type": "RuntimeError"
    }
