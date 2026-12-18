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
