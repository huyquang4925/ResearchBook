"""Tìm các trích dẫn [n] trong câu trả lời và ánh xạ về đoạn nguồn thật."""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline, backtick

from ..services.textcut import cut_text
from .citation_check import page_range_label
from .prompts import SourceRef

# [1], [2][3], [1, 2], [1-3], [1–3]. Không bắt [link](url) của Markdown hay [^1].
_CITE = re.compile(r"\[(\s*\d{1,3}(?:\s*(?:[,;]|[-–])\s*\d{1,3})*\s*)\](?!\()")
_PART = re.compile(r"(\d{1,3})\s*[-–]\s*(\d{1,3})|(\d{1,3})")
# Ngay trước dấu ngoặc là ký hiệu / từ chỉ khoảng giá trị -> là ký hiệu toán ("x ∈ [0, 1]", "miền [18, 60]"), không
# phải trích dẫn. Giao diện dùng cùng quy tắc (frontend MessageView.tsx, MindMap.tsx).
_MATH_BEFORE = re.compile(r"(?:[∈=≤≥<>]|\b(?:khoảng|đoạn|miền|interval|range))\s*$", re.IGNORECASE)  # i18n-ignore
MAX_RANGE = 20
QUOTE_CHARS = 300


def _track_code_span(state: StateInline, silent: bool) -> bool:
    # Keep raw offsets so citation matching still sees the original link and interval syntax.
    start, before = state.pos, len(state.tokens)
    matched = backtick(state, silent)
    if not silent and len(state.tokens) > before and state.tokens[-1].type == "code_inline":
        state.tokens[-1].meta["citation_span"] = (start, state.pos)
    return matched


_MARKDOWN = MarkdownIt("commonmark").enable("table")
_MARKDOWN.inline.ruler.at("backticks", _track_code_span)


def _citation_prose(text: str) -> Iterator[str]:
    if "[" not in text:
        return
    for block in _MARKDOWN.parse(text):
        if block.type == "html_block":
            yield block.content
        if block.type != "inline":
            continue
        offset = 0
        for token in block.children or []:
            if token.type != "code_inline":
                continue
            start, end = token.meta["citation_span"]
            yield block.content[offset:start]
            offset = end
        yield block.content[offset:]


def _numbers(inner: str) -> list[int]:
    nums: list[int] = []
    for part in _PART.finditer(inner):
        if part.group(3):
            nums.append(int(part.group(3)))
        else:
            a, b = int(part.group(1)), int(part.group(2))
            nums += list(range(a, b + 1)) if 0 < b - a <= MAX_RANGE else [a, b]
    return nums


def _citations(text: str, max_n: int) -> Iterator[list[int]]:
    """(các số, có phải trích dẫn) cho từng cụm [..]. Cụm NHIỀU số ([a, b], [a-b]) chỉ là trích dẫn khi mọi số đều là
    nguồn có thật - "[18, 60]" trong "tuổi từ 18 đến 60" là khoảng giá trị, giữ nguyên chữ. Đứng sau ký hiệu / từ chỉ
    khoảng (∈, =, "miền", "khoảng"...) thì không bao giờ là trích dẫn."""
    for prose in _citation_prose(text):
        for m in _CITE.finditer(prose):
            if _MATH_BEFORE.search(prose[max(0, m.start() - 16):m.start()]):
                continue
            nums = _numbers(m.group(1))
            group = len(re.findall(r"\d{1,3}", m.group(1))) > 1
            if group and not all(1 <= n <= max_n for n in nums):
                continue
            yield nums


def classify_citations(text: str, known: set[int]) -> tuple[list[int], list[int]]:
    found = dict.fromkeys(n for nums in _citations(text, len(known)) for n in nums)
    return [n for n in found if n in known], sorted(found.keys() - known)


def cited_numbers(text: str, max_n: int) -> list[int]:
    """Các số [n] hợp lệ (1..max_n) theo thứ tự xuất hiện lần đầu."""
    used, _ = classify_citations(text, set(range(1, max_n + 1)))
    return used


def make_quote(content: str, limit: int = QUOTE_CHARS) -> str:
    text = " ".join(content.split())
    if len(text) <= limit:
        return text
    # Cắt ở khoảng trắng cuối nếu nó gần giới hạn; chữ viết liền (Trung, Nhật, Thái) thì cắt ngay tại giới hạn.
    return cut_text(text, limit, near=0.8) + "…"


def citation_dict(ref: SourceRef, labels: Sequence[str] | None = None) -> dict:
    c = ref.chunk
    return {
        "n": ref.n,
        "chunk_id": c.chunk_id,
        "source_id": c.source_id,
        "source_title": c.source_title,
        "source_type": c.source_type,
        "page": c.page,
        "page_end": c.page_end,
        "page_label": page_range_label(c.page, c.page_end, labels),
        "heading": c.heading,
        "char_start": c.char_start,
        "char_end": c.char_end,
        "quote": make_quote(c.content),
    }


def map_citations(
    answer: str, refs: Sequence[SourceRef], page_labels: dict[str, list[str]] | None = None
) -> tuple[list[dict], list[int]]:
    """Trả về (citations được dùng - theo thứ tự xuất hiện, các số [n] không hợp lệ)."""
    by_n = {r.n: r for r in refs}
    used, invalid = classify_citations(answer, set(by_n))
    labels = page_labels or {}
    citations = [citation_dict(by_n[n], labels.get(by_n[n].chunk.source_id)) for n in used]
    return citations, invalid
