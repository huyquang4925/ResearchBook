"""Tách khối câu hỏi gợi ý ở cuối câu trả lời của AI.

System prompt yêu cầu AI kết thúc câu trả lời bằng:

    <followups>
    - Câu hỏi 1?
    - Câu hỏi 2?
    - Câu hỏi 3?
    </followups>

Khối này được cắt ra NGAY KHI ĐANG STREAM (người dùng không thấy thẻ), không lưu vào nội
dung câu trả lời, không dùng để tìm trích dẫn. Cách này không tốn thêm một lần gọi AI.
Nếu model không viết khối (hoặc viết sai) thì đơn giản là không có gợi ý.
"""

from __future__ import annotations

import re

from ..services.textcut import cut_text

OPEN = "<followups>"
CLOSE = "</followups>"
MAX_SUGGESTIONS = 3
MAX_CHARS = 200

_BULLET = re.compile(r"^\s*(?:[-*•–]|\d{1,2}[.)、．])\s*")
# Câu tiếng Trung ngắn hơn nhiều tính theo ký tự ("为什么？" = 4 ký tự): ngưỡng "quá ngắn" thấp hơn.
_HAN = re.compile(r"[\u3400-\u9fff]")
_CITE = re.compile(r"\s*\[\d{1,3}(?:\s*[,;–-]\s*\d{1,3})*\]")


class FollowupSplitter:
    """Nhận từng mẩu chữ đang stream; trả về phần được phép hiển thị ngay.

    Giữ lại phần cuối có thể là đầu của thẻ "<followups>" cho tới khi chắc chắn.
    """

    def __init__(self) -> None:
        self._pending = ""
        self._in_block = False
        self._block: list[str] = []

    def feed(self, text: str) -> str:
        if self._in_block:
            self._block.append(text)
            return ""
        buf = self._pending + text
        idx = buf.find(OPEN)
        if idx != -1:
            self._in_block = True
            self._pending = ""
            self._block.append(buf[idx + len(OPEN):])
            return buf[:idx]
        hold = 0
        for k in range(min(len(OPEN) - 1, len(buf)), 0, -1):
            if OPEN.startswith(buf[-k:]):
                hold = k
                break
        self._pending = buf[len(buf) - hold:] if hold else ""
        return buf[: len(buf) - hold]

    def flush(self) -> str:
        """Phần chữ còn giữ lại (khi luồng kết thúc mà không có thẻ)."""
        rest, self._pending = self._pending, ""
        return "" if self._in_block else rest

    def suggestions(self) -> list[str]:
        if not self._in_block:
            return []
        block = "".join(self._block)
        end = block.find(CLOSE)
        if end != -1:
            block = block[:end]
        return parse_questions(block)


def parse_questions(block: str) -> list[str]:
    out: list[str] = []
    for line in block.splitlines():
        q = _BULLET.sub("", line).strip().strip("\"'“”").strip()
        q = _CITE.sub("", q).strip()
        if len(q) < (3 if _HAN.search(q) else 4) or q.startswith("<"):
            continue
        if len(q) > MAX_CHARS:
            q = cut_text(q, MAX_CHARS) + "…"
        if q not in out:
            out.append(q)
        if len(out) >= MAX_SUGGESTIONS:
            break
    return out
