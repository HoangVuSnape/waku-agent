"""Voice-only action confirmation helpers."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

READ_TOOLS = frozenset({
    "list_events",
    "search_web",
    "github_read",
    "memory.search",
    "memory.get",
    "memory.recall",
})
SUPPORTED_WRITE_ACTIONS = frozenset({"create_event", "edit_event", "delete_event"})
_permissions_lock = threading.Lock()


def load_enabled_actions(home: Path) -> set[str]:
    """Read per-home voice permissions; a new action starts disabled."""
    path = home / "voice-actions.json"
    if not path.exists():
        return {"create_event"}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    enabled = payload.get("enabled", {}) if isinstance(payload, dict) else {}
    if not isinstance(enabled, dict):
        return set()
    return {name for name in SUPPORTED_WRITE_ACTIONS if enabled.get(name) is True}


def save_enabled_actions(home: Path, enabled: dict[str, bool]) -> set[str]:
    unknown = set(enabled) - SUPPORTED_WRITE_ACTIONS
    if unknown or any(type(value) is not bool for value in enabled.values()):
        raise ValueError("voice permissions contain an unknown action or non-boolean value")
    path = home / "voice-actions.json"
    selected = {name: enabled.get(name, False) for name in SUPPORTED_WRITE_ACTIONS}
    with _permissions_lock:
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps({"enabled": selected}, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
    return {name for name, allowed in selected.items() if allowed}


class VoiceToolView:
    """Expose approved readers and turn calendar writes into a proposal."""

    def __init__(self, registry, propose_action, enabled_actions: set[str] | None = None):
        self.registry = registry
        self.propose_action = propose_action
        self.enabled_actions = enabled_actions or set()

    def schemas(self) -> list[dict[str, Any]]:
        allowed = READ_TOOLS | (self.enabled_actions & SUPPORTED_WRITE_ACTIONS)
        return [schema for schema in self.registry.schemas() if schema["name"] in allowed]

    def execute(self, name: str, args: dict[str, Any], notify=None) -> str:
        if name in SUPPORTED_WRITE_ACTIONS:
            if name not in self.enabled_actions:
                return f"Voice permission for {name} is disabled."
            tool = self.registry.get(name) if hasattr(self.registry, "get") else None
            preview = getattr(tool, "preview", None)
            if preview is not None:
                try:
                    before = preview(**args)
                except RuntimeError as exc:
                    return f"{exc} Nothing was changed."
                except Exception:
                    return "I could not verify the exact event. Nothing was changed."
                if not before:
                    return "I could not find that exact event. Nothing was changed."
                args = {**args, "before": before}
            return self.propose_action(name, args)
        if name in READ_TOOLS:
            return self.registry.execute(name, args, notify=notify)
        return f"Voice does not have permission to use {name}."


def confirmation_intent(message: str, *, destructive: bool = False) -> str:
    """Accept only short, explicit voice confirmations or cancellations."""
    import re
    import unicodedata

    normalized = unicodedata.normalize("NFKD", message.casefold())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    normalized = normalized.replace("đ", "d")
    normalized = re.sub(r"[^a-z0-9 ]", "", normalized)
    normalized = " ".join(normalized.split())
    if destructive:
        if normalized in {"yes delete", "yes delete it", "delete it", "confirm delete", "xac nhan xoa",
                          "xoa di", "dong y xoa"}:
            return "confirm"
        if normalized in {"no", "cancel", "cancel it", "never mind", "huy",
                          "thoi", "khong", "khong xoa", "bo qua"}:
            return "cancel"
        return ""
    if normalized in {"yes", "yes please", "confirm", "i confirm", "do it",
                      "dong y", "dong y em", "xac nhan", "xac nhan tao",
                      "tao di", "em tao di"}:
        return "confirm"
    if normalized in {"no", "cancel", "cancel it", "never mind", "huy",
                      "thoi", "khong", "khong tao", "bo qua", "khong huy"}:
        return "cancel"
    return ""


def event_summary(args: dict[str, Any]) -> str:
    title = str(args.get("title") or "").strip()
    start = str(args.get("start") or "").strip()
    end = str(args.get("end") or "").strip()
    attendees = str(args.get("attendees") or "").strip()
    detail = f"Title: {title}. Start: {start}."
    if end:
        detail += f" End: {end}."
    if attendees:
        detail += f" Attendees: {attendees}."
    detail += " Calendar: the configured calendar."
    return detail


def action_warning(action: str, args: dict[str, Any]) -> str:
    """A plain-text read-back suitable for speech and a red UI warning."""
    before = args.get("before") if isinstance(args.get("before"), dict) else {}
    changes = args.get("changes") if isinstance(args.get("changes"), dict) else {}
    title = str(before.get("title") or args.get("title") or "(untitled event)").strip()
    when = str(before.get("start") or args.get("start") or "time not provided").strip()
    source = "Google Calendar" if args.get("source") == "google" else "Waku calendar"
    if action == "delete_event":
        return (f"WARNING: Delete '{title}' at {when} from {source}. "
                "This cannot be undone. Confirm only if this is the exact event.")
    if action == "edit_event":
        labels = {"title": "title", "start": "time", "end": "end time",
                  "attendees": "attendees", "notes": "notes"}
        details = "; ".join(
            f"{labels[key]}: {before.get(key, '') or '(empty)'} to {value or '(empty)'}"
            for key, value in changes.items() if key in labels
        )
        old = f"'{before.get('title', title)}' at {before.get('start', when)}"
        return (f"WARNING: Change {old} in {source}. {details}. "
                "Confirm only if this is the exact event and change.")
    return "Create event: " + event_summary(args)
