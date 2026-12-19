"""Narrow, read-only Iris day summaries using the existing list_events tool."""

import re
import time
from datetime import date, datetime, timedelta

from waku.loop.agent import LoopResult


def day_offset(message):
    phrase = " ".join(message.casefold().split()).rstrip("?.!")
    # Exact observed ASR variants only. Never rewrite the transcript or action requests.
    phrase = {
        "hôm nay mình có lập trị không": "hôm nay mình có lịch gì không",
        "ngày mai có lịch kỳ không": "ngày mai có lịch gì không",
        "hôm nay mình có ý vên gì không": "hôm nay mình có event gì không",
    }.get(phrase, phrase)
    match = re.fullmatch(
        r"(hôm nay|ngày mai|mai) (?:(?:mình|tôi|anh) )?có (?:lịch|event|sự kiện) gì"
        r"(?: không)?|lịch (hôm nay|ngày mai)(?: của (?:mình|tôi|anh))?(?: có gì)?",
        phrase,
    )
    if match:
        return int((match[1] or match[2]) != "hôm nay")
    return None


def summarize(output, label):
    if output.startswith("No events found"):
        if "Google Calendar" in output:
            return f"{label} không có sự kiện trên Google Calendar và lịch Waku."
        return f"{label} lịch Waku trống. Chưa kiểm tra được Google Calendar."

    items = []
    for line in output.splitlines():
        google = re.fullmatch(r"\[google:[^\]]+\] (.+?) \| ([^ ]+)(?: \| .*)?", line)
        local = re.fullmatch(r"- \[waku:\d+\] (.+): (\S+) → .*", line)
        event = google or local
        if event:
            try:
                start = datetime.fromisoformat(event[2])
            except ValueError:
                return "Không đọc được giờ sự kiện. Anh kiểm tra lại lịch nhé."
            when = "cả ngày" if len(event[2]) == 10 else start.astimezone().strftime("%H:%M")
            items.append(f"{when}, {event[1]}")
    if not items:
        return "Chưa đọc được lịch đầy đủ. Anh thử lại nhé."
    reply = f"{label}, " + ". ".join(items[:5]) + "."
    if len(items) > 5:
        reply += " Đây là năm sự kiện đầu tiên trong kết quả."
    if not output.startswith("From Google Calendar:"):
        reply += " Đây là lịch Waku. Chưa xác minh được lịch Google."
    return reply


def day_summary(message, tools, notify, history):
    question = " ".join(message.casefold().split()).rstrip("?.!")
    if question == "cuộc họp đó bắt đầu lúc mấy giờ" and len(history) >= 2:
        previous = history[-1]["content"].split("[tools used:", 1)[0]
        if day_offset(history[-2]["content"]) is not None:
            slots = re.findall(r"(?:^|, |\. )(\d{2}:\d{2}|cả ngày), ", previous)
            if len(slots) > 1:
                return LoopResult(reply="Anh muốn hỏi sự kiện nào trong lịch vừa đọc? "
                                  "Anh nói tên sự kiện giúp em nhé.")
    offset = day_offset(message)
    if offset is None:
        return None
    day = (date.today() + timedelta(days=offset)).isoformat()
    args = {"start": day, "end": day}
    started = time.perf_counter()
    output = tools.execute("list_events", args, notify=notify)
    event = {"tool": "list_events", "args": args, "output": output, "call_id": "iris-day",
             "duration_ms": int((time.perf_counter() - started) * 1000)}
    notify("tool", event)
    return LoopResult(reply=summarize(output, "Ngày mai" if offset else "Hôm nay"),
                      tool_calls=[event])
