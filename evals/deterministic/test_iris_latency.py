from evals.helpers import ScriptedClient, make_waku
from waku.ops import dashboard


def test_iris_reads_before_consolidation(tmp_path, monkeypatch):
    app = make_waku(tmp_path, client=ScriptedClient([]))
    monkeypatch.setattr(dashboard, "get_agent", lambda: app)
    events = []
    monkeypatch.setattr(app.memory, "maybe_consolidate", lambda **kw: events.append(("memory", {})))

    def emit(kind, data):
        if kind == "voice_reply":
            row = app.conn.execute("SELECT content FROM chat_log WHERE role='assistant'").fetchone()
            assert row[0].split("\n[tools used:")[0] == data["reply"]
        events.append((kind, data))

    dashboard.chat_stream("Hôm nay mình có lịch gì?", emit, session_id="iris", source="voice")
    kinds = [kind for kind, _ in events]
    assert kinds.index("voice_reply") < kinds.index("memory") < kinds.index("done")
    done = events[-1][1]
    assert done["iterations"] == 0
    assert done["tools"][0]["tool"] == "list_events"
    assert "Waku" in done["reply"] and "Google" in done["reply"]
    assert done["reply"] == events[kinds.index("voice_reply")][1]["reply"]

def test_day_requests_are_narrow():
    from waku.gateway.iris_calendar import day_offset

    assert day_offset("Ngày mai có event gì không?") == 1
    for other in ("Xóa lịch hôm nay", "Còn mai?", "Hôm nay có lịch gì với An?", "Đồng ý"):
        assert day_offset(other) is None


def test_google_rows_and_failures():
    from waku.gateway.iris_calendar import summarize

    row = "From Google Calendar:\n[google:id] Sprint planning | 2026-12-19 | private@example.org"
    assert summarize(row, "Mai") == "Mai, cả ngày, Sprint planning."
    assert "Chưa đọc" in summarize("Google Calendar read failed.", "Mai")
    assert "không có" in summarize("No events found. Checked: Google Calendar.", "Mai")


def test_observed_iris_transcripts_only_match_exact_read_requests():
    from waku.gateway.iris_calendar import day_offset

    assert day_offset("Hôm nay mình có lập trị không") == 0
    assert day_offset("Ngày mai có lịch kỳ không.") == 1
    assert day_offset("Hôm nay mình có ý vên gì không.") == 0
    assert day_offset("Xóa hôm nay mình có ý vên gì không.") is None


def test_iris_model_scoped_to_voice(tmp_path, monkeypatch):
    from evals.helpers import response, text_block

    client = ScriptedClient([
        response([text_block('{"retrieve":false,"query":"","reason":"context"}')]),
        response([text_block("10:00")]),
        response([text_block('{"facts": []}')]),
    ] * 2)
    calls = []

    def record(**kwargs):
        calls.append(kwargs["model"])
        return client._create(**kwargs)

    client.messages.create = record
    app = make_waku(tmp_path, client=client, iris_model="fast", model="normal",
                    small_model="small", consolidate_every=1)
    monkeypatch.setattr(dashboard, "get_agent", lambda: app)
    events = []
    dashboard.chat_stream("Cuộc họp đó bắt đầu lúc mấy giờ?", lambda k, e: events.append(e),
                          session_id="iris", source="voice")
    assert events[-1]["model"] == "fast"
    app.respond("Another question", source="telegram")
    assert calls == ["fast", "fast", "fast", "small", "normal", "small"]
    app.close()


def test_followup_does_not_guess_between_two_events():
    from waku.gateway.iris_calendar import day_summary

    history = [{"content": "Hôm nay mình có lịch gì?"},
               {"content": "Hôm nay, 09:00, A. 10:00, B.\n[tools used: list_events]"}]
    question = "Cuộc họp đó bắt đầu lúc mấy giờ?"
    assert "tên sự kiện" in day_summary(question, None, None, history).reply
    assert day_summary(question, None, None, []) is None
