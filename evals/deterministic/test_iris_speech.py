import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from waku.gateway.voice_text import load_pronunciations, save_pronunciations, speech_segments


def test_mixed_sentence_marks_english_terms_for_english_voice():
    text = "Anh có sprint planning lúc 9 giờ sáng."
    assert speech_segments(text) == [
        {"text": "Anh có ", "lang": "vi-VN"},
        {"text": "sprint planning", "lang": "en-US"},
        {"text": " lúc 9 giờ sáng.", "lang": "vi-VN"},
    ]


def test_multiple_terms_keep_the_original_text_and_order():
    text = "Review SQL trước buổi demo"
    segments = speech_segments(text)
    assert "".join(segment["text"] for segment in segments) == text
    assert [segment["lang"] for segment in segments] == [
        "en-US", "vi-VN", "en-US", "vi-VN", "en-US"
    ]


def test_all_voice_trial_sentences_preserve_text_and_mark_expected_english():
    cases = [
        ("Anh có sprint planning lúc 9 giờ sáng.", ["sprint planning"]),
        ("Buổi sprint planning của anh vừa đổi giờ.", ["sprint planning"]),
        ("Anh cần review bản kế hoạch trước trưa.", ["review"]),
        ("Anh có buổi review SQL lúc 14 giờ 30.", ["review", "SQL"]),
        ("Anh nhớ kiểm tra deadline của dự án nhé.", ["deadline"]),
        ("Buổi daily stand-up bắt đầu sau 5 phút.", ["daily stand-up"]),
        ("Anh có lịch họp trên Google Meet với chị Thảo.", ["Google Meet"]),
        ("Anh cần gửi feedback trước buổi demo chiều nay.", ["feedback", "demo"]),
        ("Em chưa đọc được Google Calendar nên chưa biết anh có bận không.",
         ["Google Calendar"]),
        ("Sau buổi check-in, anh còn một cuộc gọi với team thiết kế.", ["check-in", "team"]),
    ]

    for text, expected_english in cases:
        segments = speech_segments(text)
        assert "".join(segment["text"] for segment in segments) == text
        assert [segment["text"] for segment in segments if segment["lang"] == "en-US"] == expected_english


def test_speech_only_pronunciation_override_changes_audio_segments_not_input_text():
    text = "Anh có sprint planning với SQL chiều nay."
    original_transcript = text
    pronunciations = {
        "SQL": {"spoken": "ess cue ell", "lang": "en-US"},
    }

    segments = speech_segments(text, pronunciations)

    assert text == original_transcript
    assert segments == [
        {"text": "Anh có ", "lang": "vi-VN"},
        {"text": "sprint planning", "lang": "en-US"},
        {"text": " với ", "lang": "vi-VN"},
        {"text": "ess cue ell", "lang": "en-US"},
        {"text": " chiều nay.", "lang": "vi-VN"},
    ]


def test_pronunciation_dictionary_is_validated_and_persisted_per_waku_home(tmp_path):
    saved = save_pronunciations(tmp_path, {
        "SQL": "ess cue ell",
        "chị Thảo": {"spoken": "chị Thảo", "lang": "vi-VN"},
    })

    assert load_pronunciations(tmp_path) == saved
    assert (tmp_path / "iris-pronunciations.json").exists()


def test_pronunciation_dictionary_rejects_invalid_voice_languages(tmp_path):
    with pytest.raises(ValueError, match="vi-VN or en-US"):
        save_pronunciations(tmp_path, {"SQL": {"spoken": "ess cue ell", "lang": "fr-FR"}})


def test_pronunciation_admin_routes_read_and_save_the_current_waku_home(monkeypatch, tmp_path):
    from waku.ops import dashboard

    home = tmp_path / "home"
    other_home = tmp_path / "other"
    home.mkdir()
    other_home.mkdir()
    monkeypatch.setattr(dashboard, "load_settings", lambda: SimpleNamespace(home=home))

    def invoke(method, path, payload=None):
        raw = json.dumps(payload or {}).encode()
        handler = object.__new__(dashboard.Handler)
        handler.path = path
        handler.rfile = io.BytesIO(raw)
        handler.headers = {"Content-Length": str(len(raw))}
        captured = {}
        handler._send = lambda body, content_type, **kwargs: captured.update(
            body=body, content_type=content_type
        )
        getattr(handler, method)()
        return json.loads(captured["body"])

    updated = {"SQL": {"spoken": "ess cue ell", "lang": "en-US"}}
    assert invoke("do_POST", "/api/iris/pronunciations", {"pronunciations": updated}) == {
        "ok": True, "pronunciations": updated
    }
    assert invoke("do_GET", "/api/iris/pronunciations") == {
        "pronunciations": updated
    }
    assert load_pronunciations(home) == updated
    assert load_pronunciations(other_home) == {}


def test_voice_pages_keep_the_original_reply_and_select_corrections_by_url_mode():
    root = Path(__file__).resolve().parents[2] / "waku/ops/static"
    for filename, reply_target, speech_setting in (
        ("iris.js", "reply", "correctedSpeech"),
        ("iris-handsfree.js", "handsfreeReply", "handsfreeCorrectedSpeech"),
    ):
        source = (root / filename).read_text(encoding="utf-8")
        assert 'get("pronunciation") === "corrected"' in source
        assert f"body: JSON.stringify({{text, corrected: {speech_setting}}})" in source
        assert f"{reply_target}.textContent = answer;" in source


def test_unknown_words_stay_in_the_vietnamese_segment():
    text = "Buổi họp với chị Thảo lúc 9 giờ."
    assert speech_segments(text) == [{"text": text, "lang": "vi-VN"}]


def test_empty_reply_has_no_speech_segments():
    assert speech_segments("") == []


def test_calendar_trial_event_name_uses_an_english_voice_inside_vietnamese():
    assert speech_segments("Lịch Iris write permission test lúc 10 giờ.") == [
        {"text": "Lịch ", "lang": "vi-VN"},
        {"text": "Iris write permission test", "lang": "en-US"},
        {"text": " lúc 10 giờ.", "lang": "vi-VN"},
    ]
