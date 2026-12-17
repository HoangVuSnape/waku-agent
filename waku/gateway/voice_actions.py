"""Voice-only action confirmation helpers."""

from __future__ import annotations

from typing import Any

READ_TOOLS = frozenset({
    "list_events",
    "search_web",
    "github_read",
    "memory.search",
    "memory.get",
    "memory.recall",
})


class VoiceToolView:
    """Expose approved readers and turn calendar writes into a proposal."""

    def __init__(self, registry, propose_event):
        self.registry = registry
        self.propose_event = propose_event

    def schemas(self) -> list[dict[str, Any]]:
        return [schema for schema in self.registry.schemas()
                if schema["name"] in READ_TOOLS | {"create_event"}]

    def execute(self, name: str, args: dict[str, Any], notify=None) -> str:
        if name == "create_event":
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
