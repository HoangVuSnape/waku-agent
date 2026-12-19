from waku.db import connect
from waku.gateway.voice_actions import VoiceToolView
from waku.tools.calendar import make_delete_tool, make_edit_tool, make_tool


def _fixture(home):
    conn = connect(home)
    conn.executemany(
        'INSERT INTO calendar_events (id, title, start, "end", attendees, notes) '
        'VALUES (?, ?, ?, ?, ?, ?)',
        [
            (11, "Trip", "2026-12-24T09:00", "2026-12-24T10:00", "", "before"),
            (12, "Dentist", "2026-12-25T11:00", "2026-12-25T12:00", "", "other"),
        ],
    )
    conn.commit()
    return conn


def test_edit_requires_matching_preview_and_changes_only_selected_event(tmp_path):
    conn = _fixture(tmp_path)
    tool = make_edit_tool(conn, tmp_path)
    before = tool.preview(source="waku", event_id="11")
    result = tool.fn(source="waku", event_id="11", before=before, _confirmed=True,
                     changes={"title": "Trip planning", "start": "2026-12-24T10:00"})

    rows = conn.execute("SELECT id, title, start FROM calendar_events ORDER BY id").fetchall()
    assert result == "Event 'Trip' was updated."
    assert [tuple(row) for row in rows] == [
        (11, "Trip planning", "2026-12-24T10:00"), (12, "Dentist", "2026-12-25T11:00")
    ]
    assert "Trip planning" in (tmp_path / "calendar.ics").read_text(encoding="utf-8")
    conn.close()


def test_edit_refuses_a_target_that_changed_after_readback(tmp_path):
    conn = _fixture(tmp_path)
    tool = make_edit_tool(conn, tmp_path)
    before = tool.preview(source="waku", event_id="11")
    conn.execute("UPDATE calendar_events SET title = 'Changed elsewhere' WHERE id = 11")
    conn.commit()

    result = tool.fn(source="waku", event_id="11", before=before, _confirmed=True,
                     changes={"title": "Another title"})
    assert result == "The selected event changed or is no longer available. Nothing was changed."
    assert conn.execute("SELECT title FROM calendar_events WHERE id = 11").fetchone()[0] == (
        "Changed elsewhere"
    )
    conn.close()


def test_delete_removes_only_the_confirmed_event(tmp_path):
    conn = _fixture(tmp_path)
    tool = make_delete_tool(conn, tmp_path)
    before = tool.preview(source="waku", event_id="11")
    result = tool.fn(source="waku", event_id="11", before=before, _confirmed=True)

    rows = conn.execute("SELECT id, title FROM calendar_events ORDER BY id").fetchall()
    assert result == "Event 'Trip' was deleted."
    assert [tuple(row) for row in rows] == [(12, "Dentist")]
    content = (tmp_path / "calendar.ics").read_text(encoding="utf-8")
    assert "Trip" not in content and "Dentist" in content
    conn.close()


def test_delete_refuses_a_changed_target(tmp_path):
    conn = _fixture(tmp_path)
    tool = make_delete_tool(conn, tmp_path)
    before = tool.preview(source="waku", event_id="11")
    conn.execute("UPDATE calendar_events SET title = 'Changed elsewhere' WHERE id = 11")
    conn.commit()

    result = tool.fn(source="waku", event_id="11", before=before, _confirmed=True)
    assert result == "The selected event changed or is no longer available. Nothing was changed."
    assert conn.execute("SELECT COUNT(*) FROM calendar_events").fetchone()[0] == 2
    conn.close()


def test_google_write_failure_never_reports_a_success(tmp_path, monkeypatch):
    conn = connect(tmp_path)
    target = {"source": "google", "event_id": "g7", "title": "Trip",
              "start": "2026-12-24T09:00:00+07:00", "end": "",
              "attendees": "", "notes": "", "etag": "etag-7"}
    monkeypatch.setattr("waku.tools.calendar._event_snapshot", lambda *args: target)

    def fail(*args, **kwargs):
        raise TimeoutError("timeout")

    monkeypatch.setattr("waku.tools.google_calendar.edit_google_event", fail)
    tool = make_edit_tool(conn, tmp_path)
    result = tool.fn(source="google", event_id="g7", before=target, _confirmed=True,
                     changes={"title": "Trip planning"})
    assert "Google Calendar edit failed (TimeoutError)" in result
    assert "was updated" not in result
    conn.close()


def test_create_event_confirmation_is_idempotent_in_the_controlled_calendar(tmp_path):
    conn = connect(tmp_path)
    tool = make_tool(conn, tmp_path)
    args = {"title": "Trip", "start": "2026-12-24T09:00"}

    first = tool.fn(**args)
    second = tool.fn(**args)
    rows = conn.execute("SELECT title, start FROM calendar_events").fetchall()

    assert first.startswith("Event created:")
    assert "already exists (not duplicated)" in second
    assert [tuple(row) for row in rows] == [("Trip", "2026-12-24T09:00")]
    conn.close()


def test_calendar_write_tools_reject_direct_calls_without_internal_confirmation(tmp_path):
    conn = _fixture(tmp_path)
    event = conn.execute("SELECT * FROM calendar_events WHERE id = 11").fetchone()
    before = dict(event) | {"source": "waku", "event_id": "11"}
    edit = make_edit_tool(conn, tmp_path)
    delete = make_delete_tool(conn, tmp_path)
    assert "_confirmed" not in edit.input_schema["properties"]
    assert "_confirmed" not in delete.input_schema["properties"]

    assert "require an explicit Iris confirmation" in edit.fn(
        source="waku", event_id="11", before=before, changes={"title": "New"}
    )
    assert "requires an explicit Iris confirmation" in delete.fn(
        source="waku", event_id="11", before=before
    )
    assert conn.execute("SELECT COUNT(*) FROM calendar_events").fetchone()[0] == 2
    conn.close()


def test_voice_delete_must_resolve_an_exact_existing_event_before_proposal(tmp_path):
    conn = _fixture(tmp_path)
    tool = make_delete_tool(conn, tmp_path)

    class Registry:
        def schemas(self):
            return [tool.to_api()]

        def get(self, name):
            return tool if name == "delete_event" else None

    proposals = []
    view = VoiceToolView(
        Registry(), lambda action, args: proposals.append((action, args)) or "proposal",
        enabled_actions={"delete_event"},
    )
    result = view.execute("delete_event", {"source": "waku", "event_id": "999"})
    assert "could not find that exact event" in result
    assert proposals == []
    assert conn.execute("SELECT COUNT(*) FROM calendar_events").fetchone()[0] == 2
    conn.close()
