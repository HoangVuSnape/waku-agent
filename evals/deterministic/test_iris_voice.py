import shutil
import sqlite3
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from evals.helpers import ScriptedClient, make_waku, response, text_block
from waku.ops import dashboard


def test_iris_phone_reports_the_current_stage_and_recovers_from_timeout():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is required to run the offline phone UI eval")
    root = Path(__file__).resolve().parents[2]
    static = root / "waku/ops/static"
    subprocess.run(
        [node, str(Path(__file__).with_name("iris_phone_timeout.js")),
         str(static / "iris.js"), str(static / "iris-handsfree.js")],
        check=True, timeout=10,
    )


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


def test_wake_match_accepts_only_explicit_transcribed_variants_at_the_start(monkeypatch):
    monkeypatch.setenv("WAKU_WAKE_WORD", "hey iris,hey irys")
    assert dashboard.iris_wake_result("Hey, Iris! Hôm nay anh có lịch gì?") == {
        "matched": True, "message": "Hôm nay anh có lịch gì?", "stop": False
    }
    assert dashboard.iris_wake_result("Hey Irys, what is on my calendar?") == {
        "matched": True, "message": "what is on my calendar?", "stop": False
    }


@pytest.mark.parametrize("utterance", [
    "Hey Irish",
    "I heard Iris",
    "Hey, is this ready?",
    "The phrase Hey Iris starts the listener.",
])
def test_similar_or_embedded_room_speech_does_not_wake_iris(monkeypatch, utterance):
    monkeypatch.setenv("WAKU_WAKE_WORD", "hey iris,hey irys")
    assert dashboard.iris_wake_result(utterance) == {
        "matched": False, "message": "", "stop": False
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


def test_english_stop_phrase_closes_followup_window_after_normalization(monkeypatch):
    monkeypatch.setenv("WAKU_WAKE_WORD", "hey iris")
    assert dashboard.iris_wake_result("That's all!") == {
        "matched": False, "message": "", "stop": True
    }


def test_iris_session_restores_previous_turn_for_followup_context(tmp_path):
    app = make_waku(tmp_path, client=ScriptedClient([]))
    try:
        app.memory.log_chat(
            "Hôm nay anh có lịch đi chơi ngày 24/12 không?",
            "Anh có chuyến đi chơi ngày 24/12.",
            session_id="iris", source="voice",
        )
        app.session.switch("iris")

        assert app.session.history == [
            {"role": "user", "content": "Hôm nay anh có lịch đi chơi ngày 24/12 không?"},
            {"role": "assistant", "content": "Anh có chuyến đi chơi ngày 24/12."},
        ]
    finally:
        app.close()


def test_dashboard_history_finds_a_success_and_safe_voice_failure_by_session(tmp_path, monkeypatch):
    client = ScriptedClient([
        response([text_block('{"retrieve":false,"query":"","reason":"self contained"}')]),
        response([text_block("Anh có một cuộc họp lúc 9 giờ.")]),
    ])
    app = make_waku(tmp_path, client=client)
    app.session.start_new("dashboard-current")
    monkeypatch.setattr(dashboard, "get_agent", lambda: app)
    events = []
    try:
        dashboard.chat_stream("Sáng nay anh có cuộc họp nào?", lambda kind, event: events.append((kind, event)),
                              session_id="iris", source="voice")
        dashboard.record_iris_failure("Hỏi lại về buổi chiều", "response",
                                       RuntimeError("private token detail"))

        session = next(row for row in dashboard.session_list(app.conn) if row["id"] == "iris")
        history = dashboard._thread_history(app.conn, "iris")
        assert app.session.session_id == "dashboard-current"
        assert session["sources"] == ["voice"]
        assert session["last_at"]
        assert session["messages"] == 4
        assert "Anh có một cuộc họp lúc 9 giờ." in [row["content"] for row in history]
        failure = history[-1]
        assert failure["meta"] == {
            "status": "error", "stage": "response", "error_type": "RuntimeError"
        }
        assert "private token detail" not in failure["content"]
    finally:
        app.close()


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


def test_dashboard_history_identifies_voice_source_and_safe_failure_status():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE chat_log (
        id INTEGER PRIMARY KEY, role TEXT, content TEXT, session_id TEXT,
        source TEXT, meta TEXT, created_at TEXT
    )""")
    conn.executemany(
        """INSERT INTO chat_log
           (role, content, session_id, source, meta, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        [
            ("user", "Hôm nay có lịch gì?", "iris", "voice", None, "2026-12-18T10:00:00"),
            ("assistant", "[Iris response failed at response: RuntimeError]", "iris",
             "voice", ('{"status":"error","stage":"response",'
                       '"error_type":"RuntimeError"}'), "2026-12-18T10:00:01"),
        ],
    )

    sessions = dashboard.session_list(conn)
    history = dashboard._thread_history(conn, "iris")

    assert sessions[0]["id"] == "iris"
    assert sessions[0]["sources"] == ["voice"]
    assert history[1]["meta"] == {
        "status": "error", "stage": "response", "error_type": "RuntimeError"
    }
    assert "private detail" not in history[1]["content"]


def test_handsfree_discards_stale_audio_on_network_change():
    source = (Path(__file__).resolve().parents[2]
              / "waku/ops/static/iris-handsfree.js").read_text(encoding="utf-8")
    discard = source.split("function discardHandsfreeRequest() {", 1)[1].split(
        "function stopHandsfree() {", 1)[0]

    assert 'window.addEventListener("offline", () => {\n  discardHandsfreeRequest();' in source
    assert "handsfreeFrames = [];" in discard
    assert "handsfreeAbortController.abort();" in discard
    assert "handsfreeAbortController = null;" in discard
    assert "handsfreeFollowupUntil" not in discard
    assert "irisFollowupUntil = 0;" in discard
    assert 'body: encodeHandsfreeWav(frames, rate), signal: controller.signal' in source
    assert "await askIris(message, signal)" in source
    shared = (Path(__file__).resolve().parents[2] / "waku/ops/static/iris.js").read_text(encoding="utf-8")
    assert 'body: JSON.stringify({message}), signal' in shared
    assert "if (signal.aborted) return;" in source


def test_handsfree_followup_window_expires_and_requires_a_new_wake():
    source = (Path(__file__).resolve().parents[2]
              / "waku/ops/static/iris-handsfree.js").read_text(encoding="utf-8")
    process = source.split("async function processHandsfreePhrase", 1)[1].split(
        "async function askHandsfreeIris", 1)[0]
    arm = source.split("function armIrisFollowup() {", 1)[1].split(
        "async function speakHandsfree", 1)[0]

    assert "Date.now() < irisFollowupUntil" in process
    assert "if (!wake.matched) return;" in process
    assert "irisFollowupUntil = Date.now() + 8000;" in arm
    assert "irisFollowupUntil = 0;" in arm
    assert 'fetch("/api/iris/cancel", {method: "POST"})' in arm


def test_handsfree_toggle_exposes_microphone_state_and_stops_the_track():
    source = (Path(__file__).resolve().parents[2]
              / "waku/ops/static/iris-handsfree.js").read_text(encoding="utf-8")

    assert 'handsfreeButton.setAttribute("aria-pressed", "true");' in source
    assert 'handsfreeButton.setAttribute("aria-pressed", "false");' in source
    assert 'handsfreeStream.getTracks().forEach(track => track.stop());' in source
    assert 'handsfreeStatus.textContent = `Đang chờ ${irisWakeName}`;' in source


def test_handsfree_script_does_not_redeclare_the_push_to_talk_global():
    root = Path(__file__).resolve().parents[2] / "waku/ops/static"
    push_to_talk = (root / "iris.js").read_text(encoding="utf-8")
    handsfree = (root / "iris-handsfree.js").read_text(encoding="utf-8")

    # Classic script tags share a global lexical scope. A same-named top-level
    # const makes the second file fail at parse time before its wake listener
    # can register, even though `node --check` succeeds on each file alone.
    assert "const correctedSpeech =" in push_to_talk
    assert "const handsfreeCorrectedSpeech =" in handsfree
    assert "const correctedSpeech =" not in handsfree
    assert "corrected: handsfreeCorrectedSpeech" in handsfree


def test_speech_correction_mode_is_opt_in_and_preserves_the_source_text(tmp_path):
    from waku.gateway.voice_text import save_pronunciations

    text = "Anh cần đọc SQL trước buổi review."
    save_pronunciations(tmp_path, {"SQL": {"spoken": "ess cue ell", "lang": "en-US"}})

    original = dashboard.iris_speech_segments(text, tmp_path)
    corrected = dashboard.iris_speech_segments(text, tmp_path, corrected=True)

    assert "".join(segment["text"] for segment in original) == text
    assert "".join(segment["text"] for segment in corrected) != text
    assert {"text": "ess cue ell", "lang": "en-US"} in corrected
    assert text == "Anh cần đọc SQL trước buổi review."


def test_admin_permissions_payload_exposes_the_pending_red_warning(tmp_path, monkeypatch):
    from waku.gateway.voice_actions import save_enabled_actions

    save_enabled_actions(tmp_path, {"edit_event": True, "delete_event": True})
    monkeypatch.setattr(dashboard, "_pending_voice_action", {
        "action": "delete_event",
        "warning": "WARNING: Delete Trip at 2026-12-24T09:00. This cannot be undone.",
        "created_at": time.monotonic(),
        "args": {},
    })
    payload = dashboard.iris_permissions_payload(tmp_path)
    assert payload["enabled"] == ["delete_event", "edit_event"]
    assert payload["confirmation"] == {
        "action": "delete_event",
        "warning": "WARNING: Delete Trip at 2026-12-24T09:00. This cannot be undone.",
    }


def test_explicit_voice_confirmation_executes_only_the_pending_event(monkeypatch, tmp_path):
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
        settings=SimpleNamespace(model="model", home=tmp_path),
    )
    monkeypatch.setattr(dashboard, "get_agent", lambda: agent)
    monkeypatch.setattr(dashboard, "_pending_voice_action",
                        {"action": "create_event",
                         "args": {"title": "Trip", "start": "2026-12-24T09:00"},
                         "warning": "Create event", "created_at": time.monotonic()})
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
    assert dashboard._pending_voice_action is None


def test_changed_event_proposal_needs_a_fresh_confirmation(monkeypatch, tmp_path):
    created = []

    class Session:
        session_id = "dashboard"

        def switch(self, session_id):
            self.session_id = session_id

        def add_exchange(self, *args, **kwargs):
            pass

    class Registry:
        def schemas(self):
            return [{"name": "list_events"}, {"name": "create_event"}]

        def get(self, name):
            return SimpleNamespace(fn=lambda **args: created.append(args) or "Event created.")

        def execute(self, *args, **kwargs):
            raise AssertionError("proposal flow must intercept create_event")

    class Agent:
        session = Session()
        tools = Registry()
        settings = SimpleNamespace(model="model", small_model="small", home=tmp_path)

        def respond(self, message, observer, source, stream):
            updated = {"title": "Trip", "start": "2026-12-24T10:00"}
            proposal = self.tools.execute("create_event", updated)
            assert "10:00" in proposal
            return SimpleNamespace(reply="Please confirm the revised time.", tool_calls=[], iterations=1)

    agent = Agent()
    monkeypatch.setattr(dashboard, "get_agent", lambda: agent)
    monkeypatch.setattr(dashboard, "_pending_voice_action", {
        "action": "create_event", "args": {"title": "Trip", "start": "2026-12-24T09:00"},
        "warning": "old proposal", "created_at": time.monotonic(),
    })
    events = []

    dashboard.chat_stream("Move it to 10", lambda kind, event: events.append((kind, event)),
                          session_id="iris", source="voice")
    assert created == []
    assert dashboard._pending_voice_action["args"] == {
        "title": "Trip", "start": "2026-12-24T10:00"
    }
    assert "10:00" in dashboard._pending_voice_action["warning"]

    dashboard.chat_stream("Yes", lambda kind, event: events.append((kind, event)),
                          session_id="iris", source="voice")
    assert created == [{"title": "Trip", "start": "2026-12-24T10:00"}]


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
    monkeypatch.setattr(dashboard, "_pending_voice_action", {
        "action": "delete_event",
        "args": {"source": "waku", "event_id": "11"},
        "warning": "WARNING: Delete Trip",
        "created_at": time.monotonic(),
    })
    events = []
    dashboard.chat_stream(
        "Hủy", lambda kind, event: events.append((kind, event)),
        session_id="iris", source="voice",
    )
    assert dashboard._pending_voice_action is None
    assert exchanges == [("I cancelled the calendar proposal. Nothing was changed.",
                          {"action": "delete_event", "confirmed": False})]
    assert events[-1][1]["reply"] == "I cancelled the calendar proposal. Nothing was changed."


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
    monkeypatch.setattr(dashboard, "_pending_voice_action", {
        "action": "create_event",
        "args": {"title": "Trip", "start": "2026-12-24T09:00"},
        "warning": "Create event",
        "created_at": time.monotonic() - 121,
    })
    events = []
    dashboard.chat_stream(
        "Yes", lambda kind, event: events.append((kind, event)),
        session_id="iris", source="voice",
    )
    assert dashboard._pending_voice_action is None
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
    monkeypatch.setattr(dashboard, "_pending_voice_action", None)
    events = []
    dashboard.chat_stream(
        "Add a trip tomorrow", lambda kind, event: events.append((kind, event)),
        session_id="iris", source="voice",
    )
    assert executed == []
    assert dashboard._pending_voice_action["action"] == "create_event"
    assert dashboard._pending_voice_action["args"] == {
        "title": "Trip", "start": "2026-12-24T09:00"
    }
    assert time.monotonic() - dashboard._pending_voice_action["created_at"] < 8
    assert events[-1][1]["reply"] == "Please confirm."
    assert events[-1][1]["confirmation"]["action"] == "create_event"


def test_voice_delete_reads_back_red_warning_and_deletes_only_after_confirmation(
    monkeypatch, tmp_path
):
    from waku.gateway.voice_actions import save_enabled_actions

    save_enabled_actions(tmp_path, {"delete_event": True})
    deleted = []
    target = {"source": "waku", "event_id": "41", "title": "Trip",
              "start": "2026-12-24T09:00", "end": "2026-12-24T10:00",
              "attendees": "", "notes": ""}

    class Session:
        session_id = "dashboard"

        def switch(self, session_id):
            self.session_id = session_id

        def add_exchange(self, *args, **kwargs):
            pass

    class DeleteTool:
        preview = staticmethod(lambda **args: target)
        fn = staticmethod(lambda **args: deleted.append(args) or "Event 'Trip' was deleted.")

    class Registry:
        def schemas(self):
            return [{"name": "list_events"}, {"name": "delete_event"}]

        def execute(self, name, args, notify=None):
            raise AssertionError("voice must stage the action")

        def get(self, name):
            return DeleteTool() if name == "delete_event" else None

    class Agent:
        session = Session()
        tools = Registry()
        settings = SimpleNamespace(model="model", small_model="small", home=tmp_path)

        def respond(self, message, observer, source, stream):
            assert [schema["name"] for schema in self.tools.schemas()] == [
                "list_events", "delete_event"
            ]
            result = self.tools.execute("delete_event", {"source": "waku", "event_id": "41"})
            assert "PROPOSAL ONLY" in result and "WARNING" in result
            return SimpleNamespace(reply="Please confirm deleting Trip.", tool_calls=[], iterations=1)

    agent = Agent()
    monkeypatch.setattr(dashboard, "get_agent", lambda: agent)
    monkeypatch.setattr(dashboard, "_pending_voice_action", None)
    events = []
    dashboard.chat_stream("Delete my trip", lambda kind, event: events.append((kind, event)),
                          session_id="iris", source="voice")
    assert deleted == []
    warning = events[-1][1]["confirmation"]["warning"]
    assert "WARNING" in warning and "Trip" in warning and "cannot be undone" in warning

    dashboard.chat_stream("Yes, delete it", lambda kind, event: events.append((kind, event)),
                          session_id="iris", source="voice")
    assert len(deleted) == 1
    assert deleted[0]["before"] == target
    assert dashboard._pending_voice_action is None


def test_vietnamese_wake_preserves_the_question(monkeypatch):
    monkeypatch.setenv("WAKU_WAKE_WORD", "An An ơi,An An oi")
    for text in ("An An ơi!", "AN, AN ƠI", "An An oi"):
        assert dashboard.iris_wake_result(text) == {"matched": True, "message": "", "stop": False}
    assert dashboard.iris_wake_result("An An ơi, ngày mai có lịch gì?")["message"] == "ngày mai có lịch gì?"
    for text in ("An An", "Anh An ơi", "Gọi An An ơi", "An An ơiabc", "Hey Iris"):
        assert not dashboard.iris_wake_result(text)["matched"]


def test_iris_wake_hint_only_while_waiting(monkeypatch):
    monkeypatch.delenv("WAKU_WAKE_LANG", raising=False)
    monkeypatch.delenv("WAKU_IRIS_WAKE_HINT", raising=False)
    assert dashboard.iris_asr_options(True) == {}
    monkeypatch.setenv("WAKU_WAKE_LANG", "vi")
    monkeypatch.setenv("WAKU_IRIS_WAKE_HINT", "An An")
    assert dashboard.iris_asr_options(True) == {"language": "vi", "hotwords": "An An"}
    assert dashboard.iris_asr_options(False) == {"language": "vi"}
