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


def test_unknown_words_stay_in_the_vietnamese_segment():
    text = "Buổi họp với chị Thảo lúc 9 giờ."
    assert speech_segments(text) == [{"text": text, "lang": "vi-VN"}]


def test_empty_reply_has_no_speech_segments():
    assert speech_segments("") == []
