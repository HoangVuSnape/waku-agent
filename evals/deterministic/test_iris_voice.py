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
