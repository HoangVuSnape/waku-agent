import os
import subprocess
import sys

from waku.gateway.voice_actions import (
    VoiceToolView,
    action_warning,
    confirmation_intent,
    event_summary,
    load_enabled_actions,
    save_enabled_actions,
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
    view = VoiceToolView(registry, lambda action, args: "proposal",
                         enabled_actions={"create_event"})
    assert [schema["name"] for schema in view.schemas()] == [
        "list_events", "create_event"
    ]


def test_create_event_only_proposes_and_does_not_write():
    registry = Registry()
    proposals = []
    view = VoiceToolView(registry, lambda action, args: proposals.append((action, args)) or "proposal",
                         enabled_actions={"create_event"})
    result = view.execute("create_event", {"title": "Trip", "start": "2026-12-24T09:00"})
    assert result == "proposal"
    assert proposals == [("create_event", {"title": "Trip", "start": "2026-12-24T09:00"})]
    assert registry.written == []


def test_voice_view_keeps_readers_and_rejects_unapproved_tools():
    registry = Registry()
    view = VoiceToolView(registry, lambda action, args: "proposal")
    assert view.execute("list_events", {}) == "read result"
    assert view.execute("unknown_mcp.write", {}) == (
        "Voice does not have permission to use unknown_mcp.write."
    )
    assert [name for name, _ in registry.written] == ["list_events"]


def test_confirmation_intent_requires_explicit_short_reply():
    assert confirmation_intent("Đồng ý em") == "confirm"
    assert confirmation_intent("Không, hủy") == "cancel"
    assert confirmation_intent("Maybe later") == ""
    assert confirmation_intent("Yes", destructive=True) == ""
    assert confirmation_intent("Yes, delete it", destructive=True) == "confirm"
    assert confirmation_intent("Không xóa", destructive=True) == "cancel"


def test_event_summary_reads_back_details():
    assert event_summary({
        "title": "Sprint planning", "start": "2026-12-24T09:00",
        "end": "2026-12-24T10:00", "attendees": "Team",
    }) == ("Title: Sprint planning. Start: 2026-12-24T09:00. "
          "End: 2026-12-24T10:00. Attendees: Team. "
          "Calendar: the configured calendar.")


def test_voice_permissions_persist_and_new_actions_stay_disabled(tmp_path):
    assert load_enabled_actions(tmp_path) == {"create_event"}
    assert save_enabled_actions(tmp_path, {"create_event": False}) == set()
    assert load_enabled_actions(tmp_path) == set()
    assert save_enabled_actions(tmp_path, {"create_event": True}) == {"create_event"}
    assert load_enabled_actions(tmp_path) == {"create_event"}
    # A fresh read (as after a Waku restart) restores the saved grant.
    restarted_view = VoiceToolView(Registry(), lambda action, args: "proposal",
                                   enabled_actions=load_enabled_actions(tmp_path))
    assert [schema["name"] for schema in restarted_view.schemas()] == [
        "list_events", "create_event"
    ]
    check = subprocess.run(
        [sys.executable, "-c", (
         "import sys; from pathlib import Path; from waku.gateway.voice_actions import "
         "load_enabled_actions; print(','.join(sorted(load_enabled_actions(Path(sys.argv[1])))))"),
         str(tmp_path)],
        check=True, capture_output=True, text=True, env=os.environ.copy(),
    )
    assert check.stdout.strip() == "create_event"


def test_voice_permissions_reject_unknown_tools(tmp_path):
    import pytest

    with pytest.raises(ValueError, match="unknown action"):
        save_enabled_actions(tmp_path, {"newly_connected_tool": True})


def test_disabled_create_permission_hides_and_rejects_calendar_write():
    registry = Registry()
    registry.schemas = lambda: [
        {"name": "list_events"}, {"name": "create_event"},
        {"name": "newly_connected_tool"},
    ]
    proposals = []
    view = VoiceToolView(registry, lambda action, args: proposals.append(args), enabled_actions=set())
    assert [schema["name"] for schema in view.schemas()] == ["list_events"]
    assert view.execute("newly_connected_tool", {}) == (
        "Voice does not have permission to use newly_connected_tool."
    )
    assert view.execute("create_event", {"title": "Trip"}) == (
        "Voice permission for create_event is disabled."
    )
    assert proposals == []


def test_edit_and_delete_actions_need_separate_grants_and_still_propose():
    registry = Registry()
    registry.schemas = lambda: [
        {"name": "list_events"}, {"name": "edit_event"}, {"name": "delete_event"}
    ]
    proposals = []
    view = VoiceToolView(
        registry, lambda action, args: proposals.append((action, args)) or "proposal",
        enabled_actions={"edit_event"},
    )
    assert [schema["name"] for schema in view.schemas()] == ["list_events", "edit_event"]
    assert view.execute("delete_event", {"event_id": "g1"}) == (
        "Voice permission for delete_event is disabled."
    )
    assert view.execute("edit_event", {"event_id": "g1", "title": "New"}) == "proposal"
    assert proposals == [("edit_event", {"event_id": "g1", "title": "New"})]


def test_edit_preview_is_included_before_confirmation():
    registry = Registry()
    target = {"title": "Trip", "start": "2026-12-24T09:00", "source": "google"}
    registry.get = lambda name: type("PreviewTool", (), {"preview": lambda self, **args: target})()
    proposed = []
    view = VoiceToolView(
        registry, lambda action, args: proposed.append((action, args)) or "proposal",
        enabled_actions={"edit_event"},
    )
    assert view.execute("edit_event", {
        "source": "google", "event_id": "g1", "changes": {"start": "2026-12-24T10:00"}
    }) == "proposal"
    assert proposed[0][1]["before"] == target


def test_edit_and_delete_warnings_read_back_the_exact_target_and_consequence():
    before = {"title": "Trip", "start": "2026-12-24T09:00"}
    edit = action_warning("edit_event", {
        "source": "google", "before": before,
        "changes": {"start": "2026-12-24T10:00"},
    })
    delete = action_warning("delete_event", {"source": "google", "before": before})
    assert "Trip" in edit and "09:00" in edit and "10:00" in edit
    assert "WARNING" in edit
    assert "Trip" in delete and "09:00" in delete
    assert "cannot be undone" in delete
