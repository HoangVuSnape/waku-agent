import time
from types import SimpleNamespace

from waku.ops import dashboard


def test_iris_turn_uses_its_own_session_and_voice_source(monkeypatch, tmp_path):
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
        def __init__(self):
            self.session = Session()
            self.settings = SimpleNamespace(model="model", small_model="small", home=tmp_path)
            self.tools = SimpleNamespace(schemas=list, execute=lambda *args, **kwargs: "")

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


def test_explicit_voice_confirmation_executes_only_the_pending_event(monkeypatch):
    created = []
    exchanges = []

    class Session:
        session_id = "dashboard"

        def switch(self, session_id):
            self.session_id = session_id

        def add_exchange(self, message, reply, source, meta):
            exchanges.append((message, reply, source, meta))

    class Tools:
        def get(self, name):
            return SimpleNamespace(fn=lambda **args: created.append(args) or "Event created.")

    agent = SimpleNamespace(
        session=Session(), tools=Tools(),
        settings=SimpleNamespace(model="model"),
    )
    monkeypatch.setattr(dashboard, "get_agent", lambda: agent)
    monkeypatch.setattr(dashboard, "_pending_voice_event",
                        {"args": {"title": "Trip", "start": "2026-12-24T09:00"},
                         "created_at": time.monotonic()})
    events = []

    dashboard.chat_stream(
        "Đồng ý em", lambda kind, event: events.append((kind, event)),
        session_id="iris", source="voice",
    )

    assert created == [{"title": "Trip", "start": "2026-12-24T09:00"}]
    assert exchanges[0][2:] == (
        "voice", {"action": "create_event", "confirmed": True}
    )
    assert agent.session.session_id == "dashboard"
    assert events[-1][1]["reply"] == "Event created."
    assert dashboard._pending_voice_event is None


def test_voice_cancellation_clears_event_without_writing(monkeypatch):
    exchanges = []

    class Session:
        session_id = "dashboard"

        def switch(self, session_id):
            self.session_id = session_id

        def add_exchange(self, message, reply, source, meta):
            exchanges.append((reply, meta))

    class Tools:
        def get(self, name):
            raise AssertionError("cancel must never execute the calendar tool")

    agent = SimpleNamespace(
        session=Session(), tools=Tools(),
        settings=SimpleNamespace(model="model"),
    )
    monkeypatch.setattr(dashboard, "get_agent", lambda: agent)
    monkeypatch.setattr(dashboard, "_pending_voice_event", {
        "args": {"title": "Trip", "start": "2026-12-24T09:00"},
        "created_at": time.monotonic(),
    })
    events = []
    dashboard.chat_stream(
        "Hủy", lambda kind, event: events.append((kind, event)),
        session_id="iris", source="voice",
    )
    assert dashboard._pending_voice_event is None
    assert exchanges == [("I cancelled the event proposal. Nothing was changed.",
                          {"action": "create_event", "confirmed": False})]
    assert events[-1][1]["reply"] == "I cancelled the event proposal. Nothing was changed."


def test_expired_voice_proposal_cannot_be_confirmed(monkeypatch, tmp_path):
    class Session:
        session_id = "dashboard"

        def switch(self, session_id):
            self.session_id = session_id

    class Registry:
        def schemas(self):
            return []

        def execute(self, name, args, notify=None):
            raise AssertionError("expired event must not execute")

    class Agent:
        def __init__(self):
            self.session = Session()
            self.tools = Registry()
            self.settings = SimpleNamespace(model="model", small_model="small", home=tmp_path)

        def respond(self, message, observer, source, stream):
            assert message == "Yes"
            return SimpleNamespace(reply="There is no pending proposal.", tool_calls=[], iterations=1)

    monkeypatch.setattr(dashboard, "get_agent", Agent)
    monkeypatch.setattr(dashboard, "_pending_voice_event", {
        "args": {"title": "Trip", "start": "2026-12-24T09:00"},
        "created_at": time.monotonic() - 121,
    })
    events = []
    dashboard.chat_stream(
        "Yes", lambda kind, event: events.append((kind, event)),
        session_id="iris", source="voice",
    )
    assert dashboard._pending_voice_event is None
    assert events[-1][1]["reply"] == "There is no pending proposal."


def test_voice_create_event_only_collects_a_proposal_before_confirmation(monkeypatch, tmp_path):
    executed = []

    class Session:
        session_id = "dashboard"

        def switch(self, session_id):
            self.session_id = session_id

    class Registry:
        def schemas(self):
            return [{"name": "create_event"}, {"name": "send_message"}]

        def execute(self, name, args, notify=None):
            executed.append((name, args))
            return "should not execute during proposal"

        def get(self, name):
            return SimpleNamespace(fn=lambda **args: executed.append(("write", args)))

    class Agent:
        def __init__(self):
            self.session = Session()
            self.tools = Registry()
            self.settings = SimpleNamespace(model="model", small_model="small", home=tmp_path)

        def respond(self, message, observer, source, stream):
            assert [item["name"] for item in self.tools.schemas()] == ["create_event"]
            result = self.tools.execute(
                "create_event", {"title": "Trip", "start": "2026-12-24T09:00"}
            )
            assert "PROPOSAL ONLY" in result
            return SimpleNamespace(reply="Please confirm.", tool_calls=[], iterations=1)

    monkeypatch.setattr(dashboard, "get_agent", Agent)
    monkeypatch.setattr(dashboard, "_pending_voice_event", None)
    events = []
    dashboard.chat_stream(
        "Add a trip tomorrow", lambda kind, event: events.append((kind, event)),
        session_id="iris", source="voice",
    )
    assert executed == []
    assert dashboard._pending_voice_event["args"] == {
        "title": "Trip", "start": "2026-12-24T09:00"
    }
    assert time.monotonic() - dashboard._pending_voice_event["created_at"] < 8
    assert events[-1][1]["reply"] == "Please confirm."
