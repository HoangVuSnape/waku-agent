from waku.gateway.voice_text import speech_segments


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


def test_unknown_words_stay_in_the_vietnamese_segment():
    text = "Buổi họp với chị Thảo lúc 9 giờ."
    assert speech_segments(text) == [{"text": text, "lang": "vi-VN"}]


def test_empty_reply_has_no_speech_segments():
    assert speech_segments("") == []
