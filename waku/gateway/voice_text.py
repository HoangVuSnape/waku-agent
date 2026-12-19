"""Speech-only formatting shared by voice clients."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_ENGLISH_TERMS = (
    "iris write permission test",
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
_ENGLISH_TERMS_NORMALIZED = frozenset(term.casefold() for term in _ENGLISH_TERMS)
def load_pronunciations(home: Path) -> dict[str, dict[str, str]]:
    """Load local speech-only overrides from this Waku home's admin settings."""
    path = home / "iris-pronunciations.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    try:
        return _validated_pronunciations(raw)
    except ValueError:
        return {}


def save_pronunciations(home: Path, values: Any) -> dict[str, dict[str, str]]:
    """Validate and save phrase-to-speech overrides without changing chat text."""
    pronunciations = _validated_pronunciations(values)
    path = home / "iris-pronunciations.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(pronunciations, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    return pronunciations


def _validated_pronunciations(values: Any) -> dict[str, dict[str, str]]:
    if not isinstance(values, dict) or len(values) > 100:
        raise ValueError("Pronunciation dictionary must be an object with at most 100 entries.")
    result = {}
    seen = set()
    for phrase, value in values.items():
        if (not isinstance(phrase, str) or not phrase.strip() or len(phrase) > 80
                or "\n" in phrase or "\r" in phrase):
            raise ValueError("Each pronunciation key must be a non-empty phrase of at most 80 characters.")
        key = phrase.strip().casefold()
        if key in seen:
            raise ValueError("Pronunciation keys must be unique regardless of letter case.")
        seen.add(key)
        if isinstance(value, str):
            spoken = value
            lang = "en-US" if key in _ENGLISH_TERMS_NORMALIZED else "vi-VN"
        elif isinstance(value, dict) and set(value) <= {"spoken", "lang"}:
            spoken = value.get("spoken")
            default_lang = "en-US" if key in _ENGLISH_TERMS_NORMALIZED else "vi-VN"
            lang = value.get("lang", default_lang)
        else:
            raise ValueError("Each pronunciation must be text or an object with spoken text and language.")
        if (not isinstance(spoken, str) or not spoken.strip() or len(spoken) > 120
                or "\n" in spoken or "\r" in spoken):
            raise ValueError("Spoken pronunciation must be one non-empty line of at most 120 characters.")
        if not isinstance(lang, str) or lang not in {"vi-VN", "en-US"}:
            raise ValueError("Pronunciation language must be vi-VN or en-US.")
        result[phrase.strip()] = {"spoken": spoken.strip(), "lang": lang}
    return result


def speech_segments(
    text: str, pronunciations: dict[str, dict[str, str]] | None = None
) -> list[dict[str, str]]:
    """Split known English work terms from Vietnamese text for language-aware TTS.

    Without overrides, concatenated segment text matches the input exactly.
    Overrides change speech-only text; callers keep the original transcript
    separately for display. Calls without a dictionary retain the old behavior.
    """
    if not text:
        return []
    terms = {term.casefold(): "en-US" for term in _ENGLISH_TERMS}
    replacements = {}
    for phrase, value in (pronunciations or {}).items():
        if isinstance(value, str):
            lang = terms.get(phrase.casefold(), "vi-VN")
            spoken = value
        else:
            lang = value.get("lang", terms.get(phrase.casefold(), "vi-VN"))
            spoken = value.get("spoken", phrase)
        terms[phrase.casefold()] = lang
        replacements[phrase.casefold()] = spoken
    pattern = re.compile(
        r"(?i)\b(" + "|".join(
            re.escape(term) for term in sorted(terms, key=len, reverse=True)
        ) + r")\b"
    )
    segments: list[dict[str, str]] = []
    cursor = 0
    for match in pattern.finditer(text):
        if match.start() > cursor:
            segments.append({"text": text[cursor:match.start()], "lang": "vi-VN"})
        key = match.group().casefold()
        segments.append({"text": replacements.get(key, match.group()), "lang": terms[key]})
        cursor = match.end()
    if cursor < len(text):
        segments.append({"text": text[cursor:], "lang": "vi-VN"})
    return segments
