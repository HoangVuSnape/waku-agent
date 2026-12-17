from waku.gateway.voice_actions import (
    VoiceToolView,
    confirmation_intent,
    event_summary,
)


class Registry:
    def __init__(self):
        self.written = []

    def schemas(self):
        return [{"name": name, "input_schema": {}} for name in
                ("list_events", "create_event", "send_message", "unknown_mcp.write")]

    def execute(self, name, args, notify=None):
        self.written.append((name, args))
        return "read result"


def test_voice_schemas_expose_readers_and_the_confirmation_gated_calendar_write():
    registry = Registry()
    view = VoiceToolView(registry, lambda args: "proposal")
    assert [schema["name"] for schema in view.schemas()] == [
        "list_events", "create_event"
    ]


def test_create_event_only_proposes_and_does_not_write():
    registry = Registry()
    proposals = []
    view = VoiceToolView(registry, lambda args: proposals.append(args) or "proposal")
    result = view.execute("create_event", {"title": "Trip", "start": "2026-12-24T09:00"})
    assert result == "proposal"
    assert proposals == [{"title": "Trip", "start": "2026-12-24T09:00"}]
    assert registry.written == []


def test_voice_view_keeps_readers_and_rejects_unapproved_tools():
    registry = Registry()
    view = VoiceToolView(registry, lambda args: "proposal")
    assert view.execute("list_events", {}) == "read result"
    assert view.execute("unknown_mcp.write", {}) == (
        "Voice does not have permission to use unknown_mcp.write."
    )
    assert [name for name, _ in registry.written] == ["list_events"]


def test_confirmation_intent_requires_explicit_short_reply():
    assert confirmation_intent("Đồng ý em") == "confirm"
    assert confirmation_intent("Không, hủy") == "cancel"
    assert confirmation_intent("Maybe later") == ""


def test_event_summary_reads_back_details():
    assert event_summary({
        "title": "Sprint planning", "start": "2026-12-24T09:00",
        "end": "2026-12-24T10:00", "attendees": "Team",
    }) == ("Title: Sprint planning. Start: 2026-12-24T09:00. "
          "End: 2026-12-24T10:00. Attendees: Team. "
          "Calendar: the configured calendar.")
