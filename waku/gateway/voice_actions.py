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
SUPPORTED_WRITE_ACTIONS = frozenset({"create_event"})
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

    def __init__(self, registry, propose_event, enabled_actions: set[str] | None = None):
        self.registry = registry
        self.propose_event = propose_event
        self.enabled_actions = enabled_actions or set()

    def schemas(self) -> list[dict[str, Any]]:
        allowed = READ_TOOLS | (self.enabled_actions & SUPPORTED_WRITE_ACTIONS)
        return [schema for schema in self.registry.schemas() if schema["name"] in allowed]

    def execute(self, name: str, args: dict[str, Any], notify=None) -> str:
        if name == "create_event":
            if name not in self.enabled_actions:
                return "Voice permission for create_event is disabled."
            return self.propose_event(args)
        if name in READ_TOOLS:
            return self.registry.execute(name, args, notify=notify)
        return f"Voice does not have permission to use {name}."


def confirmation_intent(message: str) -> str:
    """Accept only short, explicit voice confirmations or cancellations."""
    import re
    import unicodedata

    normalized = unicodedata.normalize("NFKD", message.casefold())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    normalized = normalized.replace("đ", "d")
    normalized = re.sub(r"[^a-z0-9 ]", "", normalized)
    normalized = " ".join(normalized.split())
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
