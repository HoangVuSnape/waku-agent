"""Speech-only formatting shared by voice clients."""

from __future__ import annotations

import re

_ENGLISH_TERMS = (
    "sprint planning",
    "daily stand-up",
    "google calendar",
    "google meet",
    "check-in",
    "deadline",
    "feedback",
    "review",
    "demo",
    "team",
    "sql",
)
_TERM_PATTERN = re.compile(
    r"(?i)\b(" + "|".join(re.escape(term) for term in _ENGLISH_TERMS) + r")\b"
)


def speech_segments(text: str) -> list[dict[str, str]]:
    """Split known English work terms from Vietnamese text for language-aware TTS.

    Segment text remains byte-for-byte unchanged. Callers choose an installed
    voice for each language and fall back to one voice when unavailable.
    """
    if not text:
        return []
    segments: list[dict[str, str]] = []
    cursor = 0
    for match in _TERM_PATTERN.finditer(text):
        if match.start() > cursor:
            segments.append({"text": text[cursor:match.start()], "lang": "vi-VN"})
        segments.append({"text": match.group(), "lang": "en-US"})
        cursor = match.end()
    if cursor < len(text):
        segments.append({"text": text[cursor:], "lang": "vi-VN"})
    return segments
