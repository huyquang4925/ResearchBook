"""Bản trình bày (ghi chú Studio kind="presentation") -> tệp PowerPoint .pptx, viết thẳng Office Open XML.

Không dùng python-pptx (kéo theo Pillow, XlsxWriter... - bản cài cơ bản phải nhỏ): chỉ zipfile + chuỗi XML. Tệp mở
được trong PowerPoint, LibreOffice Impress, Google Slides, Keynote mà không bị báo "sửa chữa": có đủ
[Content_Types].xml, _rels, docProps (core / app), presentation.xml (sldSz 12192000 x 6858000 = 16:9), presProps,
viewProps, tableStyles, slide master + 5 layout + theme, notes master + theme riêng khi có ghi chú người trình bày.

Định dạng Markdown của bản trình bày (AI viết theo studio/prompts.py: presentation_instructions; giao diện xem trước
cùng định dạng và CÙNG cách chọn bố cục - frontend/src/components/studio/presentation.ts):

    # Tiêu đề bản trình bày             dòng "#" đầu tiên (thiếu -> dùng tiêu đề ghi chú)
    > lời mở đầu                        "> " trước trang đầu tiên -> ghi chú của trang bìa
    ## Tiêu đề trang chiếu              mỗi dòng "##" (hoặc "#" thứ hai trở đi) mở một trang chiếu nội dung
    - Ý ngắn [1]                        gạch đầu dòng "- " / "* " / "+ " / "• " (thụt lề = cấp 2)
    1. Ý có số                          danh sách đánh số
    ### Tên thẻ                         mở một thẻ (cột) trong trang
    dòng chữ thường                     đoạn chữ không có dấu đầu dòng
    > Lời thuyết trình                  -> ghi chú người trình bày (notes) của trang đó

Bố cục mỗi trang chọn theo cấu trúc (slide_layout()):
- section   : chỉ có tiêu đề -> trang chuyển phần (nền bìa, số thứ tự phần lớn); các trang sau ghi tên phần phía trên.
- cards     : 2-4 mục "### " -> 2-4 thẻ xếp ngang (so sánh, các ý song song).
- stats     : 2-4 gạch đầu dòng "- **62%** ý nghĩa" -> các con số lớn.
- steps     : 3-6 ý đánh số "1. **Bước** — mô tả" -> các bước / mốc nối nhau (ngang khi <= 4 bước ngắn, dọc khi nhiều).
- statement : một đoạn chữ duy nhất -> thông điệp / câu trích dẫn chữ lớn.
- bullets   : còn lại -> tiêu đề + gạch đầu dòng; trang ít ý được xen kẽ kiểu "split" (tiêu đề cột trái, ý cột phải).
Thẻ / con số / các bước quá nhiều chữ thì quay về gạch đầu dòng (tự tách trang khi không vừa).

**đậm**, *nghiêng*, <u>gạch chân</u>, ~~gạch ngang~~, `mã` giữ định dạng; "- **Ý chính**: giải thích" tô ý chính. Trích
dẫn [n] bị bỏ khỏi chữ trên trang chiếu, gom vào trang cuối "Nguồn trích dẫn" (theo ngôn ngữ của ghi chú): mỗi nguồn một
dòng "Tên nguồn, tr. 3, 5", theo thứ tự xuất hiện; ghi chú người trình bày của mỗi trang có thêm dòng nguồn của riêng
trang đó. Không có trang nội dung nào -> DeckError.

Thiết kế theo theme (studio/deck_design.py: 4 mẫu + Tuỳ chỉnh): màu nền / chữ / nhấn, phông tiêu đề - nội dung, kiểu
trang trí (khối màu, quầng sáng, đường kẻ tạp chí, dải màu). 16:9, chữ tự giảm cỡ cho vừa khung, tiêu đề quá dài tự cắt
"…". Chữ Hán: Microsoft YaHei qua phông "ea" + bảng phông theo chữ viết của theme.
"""

from __future__ import annotations

# i18n-ignore-file: nội dung tệp PowerPoint xuất ra (như nội dung ghi chú) và tên phần trong gói Office - không phải chữ
# giao diện. Thông báo lỗi cho người dùng do routers/notes.py dịch.

import io
import math
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from ..services.textcut import cut_text
from .deck_design import Theme, luminance
from .deck_design import resolve as resolve_theme
from .export import CHROME, LANGS, LOCALES, PAGES, export_lang
from .mdblocks import Run, inline_runs, xml_safe

EMU = 914400                    # 1 inch
SLIDE_W, SLIDE_H = 12192000, 6858000
W, H = SLIDE_W / EMU, SLIDE_H / EMU     # 13.333 x 7.5 inch
MX = 0.75                               # lề trái / phải
CW = W - 2 * MX                         # bề rộng vùng nội dung
EA_FONT = "Microsoft YaHei"
CODE_FONT = "Consolas"

Box = tuple[float, float, float, float]   # x, y, rộng, cao (inch)

TITLE_BOX: Box = (MX, 0.86, CW, 1.08)
BODY_TOP = 2.2
BODY_BOTTOM = 6.55
BODY_BOX: Box = (MX, BODY_TOP, 10.9, BODY_BOTTOM - BODY_TOP)
SPLIT_W = 4.75                          # cột tiêu đề của kiểu "split"
SPLIT_TITLE: Box = (MX, 1.3, SPLIT_W - MX - 0.35, 4.6)
SPLIT_BODY: Box = (SPLIT_W + 0.6, 0.9, W - SPLIT_W - 0.6 - MX, 5.7)
FOOT_Y = 6.93
FOOT_H = 0.3
COVER_TITLE: Box = (MX, 1.55, 7.6, 3.05)
COVER_SUB_Y = 5.0

BODY_SIZES = (24, 22, 20, 18, 16, 14)
SPLIT_SIZES = (24, 22, 20, 18, 16)
SOURCE_SIZES = (18, 16, 14, 12)
TITLE_SIZES = (34, 30, 27, 24, 21)
SPLIT_TITLE_SIZES = (38, 34, 30, 27, 24)
COVER_SIZES = (48, 44, 40, 36, 32, 28)
SECTION_SIZES = (44, 40, 36, 32, 28)
STATEMENT_SIZES = (36, 32, 29, 26, 23, 20)
BULLET_INDENT_PT = 27
LEVEL_INDENT_PT = 27
MAX_TITLE_CHARS = 160

NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
XML_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT = "application/vnd.openxmlformats-officedocument.presentationml"

MONTHS_EN = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December")

# Bố cục trang (slideLayout) trong tệp: số thứ tự = tên tệp slideLayoutN.xml.
L_COVER, L_CONTENT, L_SPLIT, L_SECTION, L_TITLE_ONLY = 1, 2, 3, 4, 5
LAYOUT_NAMES = {L_COVER: ("title", "Title Slide"), L_CONTENT: ("obj", "Title and Content"),
                L_SPLIT: ("twoObj", "Title Left"), L_SECTION: ("secHead", "Section Header"),
                L_TITLE_ONLY: ("titleOnly", "Title Only")}


def E(v: float) -> int:
    return int(round(v * EMU))


class DeckError(ValueError):
    """Ghi chú không có trang chiếu nào để xuất."""


# ------------------------------------------------------------------ đọc Markdown của bản trình bày

@dataclass
class Item:
    text: str                    # Markdown trong dòng (đã bỏ [n])
    level: int = 0
    bullet: bool = True
    bold: bool = False           # dòng "### " (tên thẻ / mục nhỏ)
    marker: str = ""             # danh sách đánh số: "1." / "2)" (text không gồm số; PowerPoint tự đánh số)


@dataclass
class Slide:
    title: str
    items: list[Item] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    cited: list[int] = field(default_factory=list)


@dataclass
class Deck:
    title: str
    slides: list[Slide]
    cover_notes: list[str] = field(default_factory=list)


_CITE = re.compile(r"\s*\[(\s*\d{1,3}(?:\s*(?:[,;]|[-–])\s*\d{1,3})*\s*)\](?!\()")
_PART = re.compile(r"(\d{1,3})\s*[-–]\s*(\d{1,3})|(\d{1,3})")
_HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_BULLET = re.compile(r"^(\s*)[-*+•]\s+(.*)$")
_NUMBER = re.compile(r"^(\s*)(\d{1,3}[.)])\s+(.*)$")
_QUOTE = re.compile(r"^\s{0,3}>\s?(.*)$")
_HR = re.compile(r"^\s{0,3}([-*_])(?:\s*\1){2,}\s*$")
_FENCE = re.compile(r"^\s{0,3}(```|~~~)")


def take_citations(text: str, valid: set[int]) -> tuple[str, list[int]]:
    """Bỏ các cụm [n] là trích dẫn (mọi số đều là nguồn có thật) khỏi chữ -> (chữ sạch, các số theo thứ tự).
    Cụm không phải trích dẫn ("[18, 60]" khi không có nguồn 60) giữ nguyên."""
    found: list[int] = []

    def repl(m: re.Match) -> str:
        nums: list[int] = []
        for part in _PART.finditer(m.group(1)):
            if part.group(3):
                nums.append(int(part.group(3)))
            else:
                a, b = int(part.group(1)), int(part.group(2))
                nums += list(range(a, b + 1)) if 0 < b - a <= 20 else [a, b]
        if not nums or not all(n in valid for n in nums):
            return m.group(0)
        found.extend(nums)
        return ""

    # Cụm [n] bị bỏ cùng khoảng trắng ngay trước nó: "ý [1]." -> "ý."; khoảng trắng kiểu Pháp ("texte :") giữ nguyên.
    return " ".join(_CITE.sub(repl, text).split()), found


def parse_deck(md: str, valid: set[int], fallback_title: str = "") -> Deck:
    title: str | None = None
    slides: list[Slide] = []
    cover_notes: list[str] = []
    loose: list[Item] = []          # chữ trước trang đầu tiên (chỉ dùng khi không có "##" nào)
    stack: list[int] = []

    def target_items() -> list[Item]:
        return slides[-1].items if slides else loose

    for raw in (md or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if _FENCE.match(raw):
            continue                     # bỏ lớp ``` bọc ngoài (nếu có); chữ bên trong vẫn đọc như thường
        line = raw.rstrip()
        if not line.strip() or _HR.match(line):
            stack = []
            continue
        m = _HEADING.match(line)
        if m:
            stack = []
            text, nums = take_citations(m.group(2), valid)
            level = len(m.group(1))
            if level == 1 and title is None and not slides:
                title = text
            elif level <= 2:
                slides.append(Slide(text, cited=list(nums)))
            else:
                target_items().append(Item(text, bullet=False, bold=True))
                if slides:
                    slides[-1].cited += nums
            continue
        m = _QUOTE.match(line)
        if m:
            text, nums = take_citations(m.group(1), valid)
            if text:
                (slides[-1].notes if slides else cover_notes).append(text)
            if slides:
                slides[-1].cited += nums
            continue
        m = _BULLET.match(line)
        n = None if m else _NUMBER.match(line)
        if m or n:
            indent = len((m or n).group(1).replace("\t", "    "))
            while stack and stack[-1] > indent:
                stack.pop()
            if not stack or stack[-1] < indent:
                stack.append(indent)
            level = min(len(stack) - 1, 2)
            text, nums = take_citations(m.group(2) if m else n.group(3), valid)
            if text:
                target_items().append(Item(text, level=level, bullet=m is not None,
                                           marker="" if m else n.group(2)))
            if slides:
                slides[-1].cited += nums
            continue
        stack = []
        text, nums = take_citations(line.strip(), valid)
        if text:
            target_items().append(Item(text, bullet=False))
        if slides:
            slides[-1].cited += nums
    deck_title = title or fallback_title
    if not slides and loose:
        slides = [Slide(deck_title, loose)]
    if not slides:
        raise DeckError("empty deck")
    return Deck(title=deck_title, slides=slides, cover_notes=cover_notes)


# ------------------------------------------------------------------ chọn bố cục theo cấu trúc trang

_LEAD = re.compile(r"^\s*\*\*(?P<lead>[^*\n]{1,90}?)\*\*\s*(?:[:：—–-]\s*)?(?P<rest>.*)$")
_DIGIT = re.compile(r"\d")
STAT_MAX_CHARS = 14


def split_lead(md: str) -> tuple[str | None, str]:
    """"**Ý chính**: giải thích" -> ("Ý chính", "giải thích"); không có phần in đậm đầu dòng -> (None, chữ)."""
    m = _LEAD.match(md)
    if not m:
        return None, md
    return m.group("lead").strip(), m.group("rest").strip()


def stat_parts(md: str) -> tuple[str, str] | None:
    """"**62%** số người..." -> ("62%", "số người..."): con số ngắn (có chữ số) in đậm ở đầu + phần giải thích."""
    lead, rest = split_lead(md)
    if lead and rest and len(_plain(lead)) <= STAT_MAX_CHARS and _DIGIT.search(lead):
        return lead, rest
    return None


def card_groups(items: list[Item]) -> list[tuple[str, list[Item]]]:
    groups: list[tuple[str, list[Item]]] = []
    for it in items:
        if it.bold:
            groups.append((it.text, []))
        elif groups:
            groups[-1][1].append(it)
    return groups


def step_groups(items: list[Item]) -> list[tuple[str, list[Item]]]:
    """Ý đánh số cấp ngoài cùng + các ý con / dòng chữ ngay sau nó."""
    groups: list[tuple[str, list[Item]]] = []
    for it in items:
        if it.level == 0 and it.marker:
            groups.append((it.text, []))
        elif groups:
            groups[-1][1].append(it)
    return groups


def slide_layout(slide: Slide) -> str:
    """section | cards | stats | steps | statement | bullets (xem docstring đầu tệp). Giống slideLayout() ở
    frontend/src/components/studio/presentation.ts."""
    items = slide.items
    if not items:
        return "section"
    heads = [i for i in items if i.bold]
    if items[0].bold and 2 <= len(heads) <= 4 and all(card_groups(items)[k][1] for k in range(len(heads))):
        return "cards"
    if not heads and 2 <= len(items) <= 4 and all(i.level == 0 and i.bullet and stat_parts(i.text) for i in items):
        return "stats"
    top = [i for i in items if i.level == 0]
    if not heads and 3 <= len(top) <= 6 and all(i.marker for i in top) and items[0].marker:
        return "steps"
    if len(items) == 1 and not items[0].bullet and not items[0].bold and not items[0].marker:
        return "statement"
    return "bullets"


# ------------------------------------------------------------------ ước lượng chữ có vừa khung không

# Độ rộng trung bình của phông so với Arial (đo gần đúng; dùng để chọn cỡ chữ cho vừa).
FONT_WIDTH = {
    "Segoe UI": 1.02, "Segoe UI Semibold": 1.05, "Segoe UI Light": 0.98, "Segoe UI Black": 1.16, "Calibri": 0.9,
    "Calibri Light": 0.88, "Arial": 1.0, "Cambria": 0.98, "Constantia": 0.98, "Candara": 0.94, "Corbel": 0.92,
    "Palatino Linotype": 1.0, "Times New Roman": 0.9, "Verdana": 1.16, "Tahoma": 1.0, "Sitka Text": 1.06,
}


def _char_em(ch: str) -> float:
    if unicodedata.east_asian_width(ch) in "WF":
        return 1.0
    if unicodedata.combining(ch):
        return 0.0
    if ch == " ":
        return 0.28
    if ch.isupper() or ch in "mwMW@%":
        return 0.68
    if ch in "ilIjtf.,;:!'|()[]":
        return 0.3
    return 0.55


def _tokens(text: str) -> list[str]:
    """Chia chữ thành các đơn vị xuống dòng: từ (kèm dấu cách sau) hoặc từng chữ Hán."""
    out: list[str] = []
    buf = ""
    for ch in text:
        if unicodedata.east_asian_width(ch) in "WF":
            if buf:
                out.append(buf)
                buf = ""
            out.append(ch)
        elif ch == " ":
            out.append(buf + " ")
            buf = ""
        else:
            buf += ch
    if buf:
        out.append(buf)
    return out


def count_lines(text: str, size_pt: float, width_pt: float, bold: bool = False, factor: float = 1.0) -> int:
    """Số dòng chữ chiếm khi xuống dòng theo từ trong khung rộng width_pt (ước lượng, hơi dư cho an toàn)."""
    scale = size_pt * (1.06 if bold else 1.0) * factor
    lines, used = 1, 0.0
    for tok in _tokens(text):
        w = sum(_char_em(c) for c in tok) * scale
        if used and used + w - (0.28 * scale if tok.endswith(" ") else 0) > width_pt:
            lines += 1
            used = 0.0
        while w > width_pt:                      # một "từ" dài hơn cả dòng (link...)
            lines += 1
            w -= width_pt
        used += w
    return lines


def _plain(md: str) -> str:
    return "".join(r.text for r in inline_runs(md))


def _text_h(md: str, size: float, width_in: float, font: str, bold: bool = False, spacing: float = 1.2) -> float:
    """Chiều cao (inch) của một đoạn chữ Markdown ở cỡ size trong khung rộng width_in."""
    lines = count_lines(_plain(md), size, width_in * 72, bold, FONT_WIDTH.get(font, 1.0))
    return lines * size * spacing / 72


def _items_height(items: list[Item], size: float, width_in: float, font: str) -> float:
    total = 0.0
    for i, it in enumerate(items):
        indent = ((BULLET_INDENT_PT if it.bullet or it.marker else 0) + LEVEL_INDENT_PT * it.level) / 72
        sz = size * (0.9 if it.level else 1.0)
        total += _text_h(it.text, sz, width_in - indent, font, it.bold)
        if i:
            total += size * 0.5 / 72
    return total


def fit_size(items: list[Item], sizes: tuple[int, ...], box: Box, font: str = "Arial") -> int | None:
    """Cỡ chữ lớn nhất để các ý vừa khung; không cỡ nào vừa -> None."""
    for size in sizes:
        if _items_height(items, size, box[2], font) <= box[3]:
            return size
    return None


def _split(items: list[Item], sizes: tuple[int, ...], box: Box, font: str) -> list[tuple[list[Item], int]]:
    """Chia các ý thành các phần vừa khung (mỗi phần một trang chiếu, cùng tiêu đề)."""
    size = fit_size(items, sizes, box, font)
    if size is not None or len(items) <= 1:
        return [(items, size or sizes[-1])]
    half = math.ceil(len(items) / 2)
    return _split(items[:half], sizes, box, font) + _split(items[half:], sizes, box, font)


def _fit_title(text: str, sizes: tuple[int, ...], width_in: float, height_in: float, max_lines: int,
               font: str = "Arial", bold: bool = True) -> tuple[str, int]:
    """(tiêu đề, cỡ chữ) vừa khung: giảm cỡ, vẫn không vừa thì cắt bớt + "…"."""
    text = " ".join(text.split())
    if len(text) > MAX_TITLE_CHARS:
        text = cut_text(text, MAX_TITLE_CHARS) + "…"
    width_pt, height_pt = width_in * 72, height_in * 72
    factor = FONT_WIDTH.get(font, 1.0)
    for size in sizes:
        lines = count_lines(_plain(text), size, width_pt, bold, factor)
        if lines <= max_lines and lines * size * 1.05 <= height_pt:
            return text, size
    size = sizes[-1]
    while len(text) > 10 and count_lines(_plain(text), size, width_pt, bold, factor) > max_lines:
        text = cut_text(text, int(len(text) * 0.9)).rstrip(" ,.;:") + "…"
    return text, size


def _fit_block(texts: list[str], sizes: tuple[int, ...], width_in: float, height_in: float, font: str,
               bold: bool = False) -> int | None:
    """Cỡ chữ lớn nhất để MỖI đoạn (mỗi đoạn một khung riêng rộng width_in, xếp cạnh nhau) cao <= height_in."""
    for size in sizes:
        if all(_text_h(t, size, width_in, font, bold) <= height_in for t in texts):
            return size
    return None


# ------------------------------------------------------------------ XML

def _x(text: str) -> str:
    return escape(xml_safe(text))


def _clr(color: str, alpha: float | None = None) -> str:
    if alpha is None:
        return f'<a:srgbClr val="{color}"/>'
    return f'<a:srgbClr val="{color}"><a:alpha val="{int(alpha * 100000)}"/></a:srgbClr>'


def _fill(color: str | None = None, alpha: float | None = None, grad: tuple[str, str, float] | None = None) -> str:
    if grad:
        c1, c2, angle = grad
        return (f'<a:gradFill rotWithShape="1"><a:gsLst><a:gs pos="0">{_clr(c1)}</a:gs>'
                f'<a:gs pos="100000">{_clr(c2)}</a:gs></a:gsLst><a:lin ang="{int(angle * 60000)}" scaled="0"/>'
                '</a:gradFill>')
    if color is None:
        return "<a:noFill/>"
    return f"<a:solidFill>{_clr(color, alpha)}</a:solidFill>"


class _Lang:
    def __init__(self, lang: str):
        self.code = LOCALES.get(lang, "vi-VN")

    def rpr(self, size: float | None = None, color: str | None = None, *, font: str = "Arial",
            bold: bool | None = None, italic: bool = False, code: bool = False, underline: bool = False,
            strike: bool = False, spc: int | None = None, alpha: float | None = None, tag: str = "a:rPr") -> str:
        attrs = f' lang="{self.code}" altLang="en-US"'
        if size:
            attrs += f' sz="{int(round(size * 100))}"'
        if bold is not None:
            attrs += f' b="{1 if bold else 0}"'
        if italic:
            attrs += ' i="1"'
        if underline:
            attrs += ' u="sng"'
        if strike:
            attrs += ' strike="sngStrike"'
        if spc:
            attrs += f' spc="{spc}"'
        attrs += ' dirty="0"'
        fill = f"<a:solidFill>{_clr(color, alpha)}</a:solidFill>" if color else ""
        latin = CODE_FONT if code else font
        return (f'<{tag}{attrs}>{fill}<a:latin typeface="{latin}"/><a:ea typeface="{EA_FONT}"/>'
                f'<a:cs typeface="{latin}"/></{tag}>')


@dataclass
class _Ctx:
    th: Theme
    lg: _Lang
    lang: str
    deck_title: str
    section: str = ""            # tên phần đang mở (trang chuyển phần gần nhất)
    sections: int = 0
    bullets_seen: int = 0
    number: int = 1              # số trang của trang đang dựng (trang bìa = 1)


def _runs_xml(runs: list[Run], lg: _Lang, size: float, color: str, *, font: str, bold: bool = False,
              strong: str | None = None, spc: int | None = None, italic: bool = False) -> str:
    """Các đoạn chữ có định dạng -> <a:r>. strong: màu riêng cho chữ in đậm (ý chính đầu dòng)."""
    out = []
    for r in runs:
        if not r.text:
            continue
        c = strong if (strong and r.bold and not bold) else color
        rpr = lg.rpr(size, c, font=font, bold=bold or r.bold, italic=italic or r.italic, code=r.code,
                     underline=r.underline, strike=r.strike, spc=spc)
        for i, piece in enumerate(r.text.split("\n")):
            if i:
                out.append(f"<a:br>{lg.rpr(size, c, font=font)}</a:br>")
            if piece:
                out.append(f"<a:r>{rpr}<a:t>{_x(piece)}</a:t></a:r>")
    return "".join(out)


def _p(text_xml: str, lg: _Lang, size: float, color: str, font: str, ppr: str = "<a:pPr/>") -> str:
    return f'<a:p>{ppr}{text_xml}{lg.rpr(size, color, font=font, tag="a:endParaRPr")}</a:p>'


def _ppr(align: str = "l", before: float = 0, spacing: int = 100, extra: str = "<a:buNone/>",
         mar: int = 0, indent: int = 0, lvl: int = 0) -> str:
    return (f'<a:pPr marL="{mar}" indent="{indent}" lvl="{lvl}" algn="{align}"><a:lnSpc><a:spcPct val="'
            f'{spacing * 1000}"/></a:lnSpc><a:spcBef><a:spcPts val="{int(before * 100)}"/></a:spcBef>{extra}</a:pPr>')


def _md_p(md: str, ctx: _Ctx, size: float, color: str, *, font: str | None = None, bold: bool = False,
          align: str = "l", before: float = 0, spacing: int = 100, strong: str | None = None,
          spc: int | None = None) -> str:
    font = font or ctx.th.body_font
    return _p(_runs_xml(inline_runs(md), ctx.lg, size, color, font=font, bold=bold, strong=strong, spc=spc), ctx.lg,
              size, color, font, _ppr(align, before, spacing))


class _Canvas:
    """Các hình của một trang (id tự tăng; id 1 là nhóm gốc)."""

    def __init__(self) -> None:
        self.shapes: list[str] = []
        self.sid = 1

    def _id(self) -> int:
        self.sid += 1
        return self.sid

    def rect(self, box: Box, color: str | None = None, *, alpha: float | None = None, geom: str = "rect",
             radius: float = 0.0, line: str | None = None, line_w: float = 0.75, grad=None, name: str = "Shape"):
        x, y, w, h = box
        sid = self._id()
        av = "<a:avLst/>"
        if geom == "roundRect":
            adj = int(min(50000, radius / max(0.01, min(w, h)) * 100000))
            av = f'<a:avLst><a:gd name="adj" fmla="val {adj}"/></a:avLst>'
        ln = (f'<a:ln w="{int(line_w * 12700)}"><a:solidFill>{_clr(line)}</a:solidFill></a:ln>' if line
              else "<a:ln><a:noFill/></a:ln>")
        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{name} {sid}"/><p:cNvSpPr/><p:nvPr userDrawn="1"/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="{geom}">{av}</a:prstGeom>{_fill(color, alpha, grad)}{ln}</p:spPr>'
            f'<p:txBody><a:bodyPr rtlCol="0" anchor="ctr"/><a:lstStyle/><a:p><a:endParaRPr lang="en-US" dirty="0"/>'
            '</a:p></p:txBody></p:sp>')

    def text(self, box: Box, paras: str, *, anchor: str = "t", name: str = "TextBox", ph: str = "",
             autofit: bool = False, inset: float = 0.0, fill: str | None = None, user_drawn: bool = False) -> None:
        x, y, w, h = box
        sid = self._id()
        nvpr = f"<p:nvPr>{ph}</p:nvPr>" if ph else ('<p:nvPr userDrawn="1"/>' if user_drawn else "<p:nvPr/>")
        cnv = '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>' if ph else '<p:cNvSpPr txBox="1"/>'
        geom = "" if ph else f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{_fill(fill)}'
        ins = E(inset)
        fit = "<a:normAutofit/>" if autofit else "<a:noAutofit/>"
        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{name} {sid}"/>{cnv}{nvpr}</p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm>{geom}</p:spPr>'
            f'<p:txBody><a:bodyPr vert="horz" wrap="square" lIns="{ins}" tIns="{ins}" rIns="{ins}" bIns="{ins}" '
            f'rtlCol="0" anchor="{anchor}">{fit}</a:bodyPr><a:lstStyle/>{paras}</p:txBody></p:sp>')


_TREE_HEAD = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
              '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/>'
              '<a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')


def _bg(color: str | None = None, grad: tuple[str, str, float] | None = None) -> str:
    return f"<p:bg><p:bgPr>{_fill(color, grad=grad)}<a:effectLst/></p:bgPr></p:bg>"


def _cover_bg(th: Theme) -> str:
    return _bg(grad=(th.cover_bg, th.cover_bg2, 35.0)) if th.cover_bg2 else _bg(th.cover_bg)


def _sld(c: _Canvas, bg: str = "") -> str:
    return (f'{XML_HEAD}<p:sld {NS}><p:cSld>{bg}<p:spTree>{_TREE_HEAD}{"".join(c.shapes)}</p:spTree></p:cSld>'
            f'<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


# ------------------------------------------------------------------ các phần chung của trang nội dung

def _title(c: _Canvas, ctx: _Ctx, text: str, box: Box = TITLE_BOX, sizes: tuple[int, ...] = TITLE_SIZES,
           max_lines: int = 2, color: str | None = None, anchor: str = "t", align: str = "l") -> int:
    th = ctx.th
    text, size = _fit_title(text, sizes, box[2], box[3], max_lines, th.title_font, th.title_bold)
    para = _p(_runs_xml(inline_runs(text), ctx.lg, size, color or th.title, font=th.title_font, bold=th.title_bold),
              ctx.lg, size, color or th.title, th.title_font, _ppr(align, 0, 92))
    c.text(box, para, ph='<p:ph type="title"/>', anchor=anchor, name="Title")
    return size


def _kicker(c: _Canvas, ctx: _Ctx, split: bool = False) -> None:
    """Tên phần đang mở (sau một trang chuyển phần) ghi nhỏ phía trên tiêu đề, cạnh thanh nhấn."""
    if not ctx.section:
        return
    th = ctx.th
    x = MX if th.base == "editorial" else MX + 0.72
    y = (0.6 if split else 0.4) + (0.02 if th.base == "editorial" else 0)
    w = (SPLIT_W - 0.3 if split else W - MX) - x
    text = _plain(ctx.section) if th.base == "editorial" else _plain(ctx.section).upper()
    text, _ = _fit_title(text, (11,), w, 0.3, 1, th.body_font, True)
    color = th.accent2 if th.base == "vivid" else th.accent
    c.text((x, y, w, 0.32), _p(_runs_xml([Run(text)], ctx.lg, 11, color, font=th.body_font, bold=True, spc=120),
                               ctx.lg, 11, color, th.body_font), anchor="ctr", name="Kicker")


def _finish(c: _Canvas, ctx: _Ctx, split: bool = False) -> str:
    """Thêm tên phần + số trang rồi đóng trang nội dung. Số trang là trường "slidenum" có sẵn số hiện tại (ứng dụng
    không cập nhật trường vẫn hiện đúng)."""
    th, lg = ctx.th, ctx.lg
    _kicker(c, ctx, split)
    fld = (f'<a:fld id="{{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}}" type="slidenum">'
           f'{lg.rpr(10, th.muted, font=th.body_font, bold=True)}<a:t>{ctx.number}</a:t></a:fld>')
    c.text((W - MX - 1.2, FOOT_Y, 1.2, FOOT_H), _p(fld, lg, 10, th.muted, th.body_font, _ppr("r")), anchor="ctr",
           name="Slide Number")
    return _sld(c)


def _bullet_ppr(item: Item, size: float, ctx: _Ctx) -> str:
    th = ctx.th
    space = size * 0.5
    if item.bullet:
        mar = int((BULLET_INDENT_PT + LEVEL_INDENT_PT * item.level) * 12700)
        if item.level:
            char, pct, color = ("·", 140, th.muted) if th.base == "editorial" else ("–", 100, th.muted)
        else:
            char, pct = {"editorial": ("–", 100), "vivid": ("■", 62)}.get(th.base, ("●", 62))
            color = th.accent
        extra = (f'<a:buClr>{_clr(color)}</a:buClr><a:buSzPct val="{pct * 1000}"/><a:buFont typeface="Arial"/>'
                 f'<a:buChar char="{char}"/>')
        return _ppr("l", space, 108, extra, mar, -BULLET_INDENT_PT * 12700, min(item.level, 8))
    if item.marker:
        mar = int((BULLET_INDENT_PT + LEVEL_INDENT_PT * item.level) * 12700)
        extra = (f'<a:buClr>{_clr(th.accent)}</a:buClr><a:buSzPct val="100000"/><a:buFont typeface="{th.body_font}"/>'
                 '<a:buAutoNum type="arabicPeriod"/>')
        return _ppr("l", space, 108, extra, mar, -BULLET_INDENT_PT * 12700, min(item.level, 8))
    return _ppr("l", space, 108, "<a:buNone/>", int(LEVEL_INDENT_PT * item.level * 12700), 0)


def _items_xml(items: list[Item], size: float, ctx: _Ctx) -> str:
    th = ctx.th
    paras = []
    for it in items:
        sz = size * (0.9 if it.level else 1.0)
        color = th.title if it.bold else th.text
        font = th.title_font if it.bold else th.body_font
        runs = _runs_xml(inline_runs(it.text), ctx.lg, sz, color, font=font, bold=it.bold, strong=th.title)
        paras.append(_p(runs, ctx.lg, sz, color, font, _bullet_ppr(it, size, ctx)))
    return "".join(paras)


# ------------------------------------------------------------------ từng bố cục

def _bullets_slide(slide: Slide, items: list[Item], size: int, ctx: _Ctx) -> str:
    c = _Canvas()
    _title(c, ctx, slide.title)
    if items:
        c.text(BODY_BOX, _items_xml(items, size, ctx), ph='<p:ph idx="1"/>', autofit=True, name="Content")
    return _finish(c, ctx)


def _split_slide(slide: Slide, items: list[Item], size: int, ctx: _Ctx) -> str:
    c = _Canvas()
    _title(c, ctx, slide.title, SPLIT_TITLE, SPLIT_TITLE_SIZES, max_lines=5)
    c.text(SPLIT_BODY, _items_xml(items, size, ctx), ph='<p:ph idx="1"/>', autofit=True, anchor="ctr",
           name="Content")
    return _finish(c, ctx, split=True)


def _card_style(ctx: _Ctx) -> dict:
    th = ctx.th
    light = th.base in ("clean", "vivid", "editorial")
    return {"fill": th.surface, "line": th.line if light else None, "geom": "roundRect" if th.rounded else "rect"}


def _cards_slide(slide: Slide, ctx: _Ctx) -> str | None:
    th = ctx.th
    groups = card_groups(slide.items)
    n = len(groups)
    gap = 0.3
    cw = (CW - gap * (n - 1)) / n
    pad = 0.32
    inner = cw - 2 * pad
    avail = BODY_BOTTOM - BODY_TOP - 0.15
    head_size = _fit_block([g[0] for g in groups], (24, 22, 20, 18, 16), inner, 1.3, th.title_font, th.title_bold)
    if head_size is None:
        return None
    head_h = max(_text_h(g[0], head_size, inner, th.title_font, th.title_bold) for g in groups)
    head_top = 0.5                       # thanh nhấn + số thứ tự "01" phía trên tên thẻ
    body_box_h = avail - 2 * pad - head_top - head_h - 0.18
    body_size = None
    for size in (20, 18, 17, 16, 15, 14, 13, 12):
        if all(_items_height(items, size, inner, th.body_font) <= body_box_h for _, items in groups):
            body_size = size
            break
    if body_size is None:
        return None
    need = max(_items_height(items, body_size, inner, th.body_font) for _, items in groups)
    card_h = min(avail, max(3.0, 2 * pad + head_top + head_h + 0.18 + need + 0.1))
    top = BODY_TOP + 0.05
    c = _Canvas()
    _title(c, ctx, slide.title)
    st = _card_style(ctx)
    for k, (head, items) in enumerate(groups):
        x = MX + k * (cw + gap)
        c.rect((x, top, cw, card_h), st["fill"], geom=st["geom"], radius=0.14, line=st["line"], name="Card")
        num_color = th.accent2 if (th.base == "vivid" and k % 2) else th.accent
        c.rect((x + pad, top + pad + 0.1, 0.36, 0.05), num_color, name="Card Accent")
        c.text((x + pad + 0.48, top + pad - 0.02, inner - 0.48, 0.3),
               _p(_runs_xml([Run(f"{k + 1:02d}")], ctx.lg, 12, num_color, font=th.body_font, bold=True, spc=100),
                  ctx.lg, 12, num_color, th.body_font), anchor="ctr", name="Card Number")
        y = top + pad + head_top
        c.text((x + pad, y, inner, head_h + 0.05),
               _md_p(head, ctx, head_size, th.title, font=th.title_font, bold=th.title_bold, spacing=95),
               name="Card Title")
        if items:
            c.text((x + pad, y + head_h + 0.18, inner, max(0.3, top + card_h - pad - (y + head_h + 0.18))),
                   _items_xml(items, body_size, ctx), name="Card Body")
    return _finish(c, ctx)


def _stats_slide(slide: Slide, ctx: _Ctx) -> str | None:
    th = ctx.th
    stats = [stat_parts(i.text) for i in slide.items]
    n = len(stats)
    gap = 0.3
    cw = (CW - gap * (n - 1)) / n
    pad = 0.3
    inner = cw - 2 * pad
    fig_size = None
    for size in (66, 60, 54, 48, 42, 36):
        if all(count_lines(_plain(f), size, inner * 72, True, FONT_WIDTH.get(th.title_font, 1.0)) == 1
               for f, _ in stats):
            fig_size = size
            break
    if fig_size is None:
        return None
    label_size = _fit_block([lbl for _, lbl in stats], (20, 18, 17, 16, 15, 14, 13), inner, 1.9, th.body_font)
    if label_size is None:
        return None
    label_h = max(_text_h(lbl, label_size, inner, th.body_font) for _, lbl in stats)
    fig_h = fig_size * 1.15 / 72
    block_h = 0.25 + fig_h + 0.2 + label_h + 0.3
    top = BODY_TOP + max(0.1, (BODY_BOTTOM - BODY_TOP - block_h) / 2 - 0.15)
    boxed = th.base in ("midnight", "vivid")
    st = _card_style(ctx)
    c = _Canvas()
    _title(c, ctx, slide.title)
    for k, (fig, label) in enumerate(stats):
        x = MX + k * (cw + gap)
        color = th.accent2 if (th.base == "vivid" and k % 2) else th.accent
        if boxed:
            c.rect((x, top, cw, block_h), st["fill"], geom=st["geom"], radius=0.14, line=st["line"], name="Stat Card")
        else:
            c.rect((x, top, cw, 0.04 if th.base == "editorial" else 0.06), th.line if th.base == "editorial" else color,
                   name="Stat Rule")
        c.text((x + pad, top + 0.25, inner, fig_h),
               _md_p(fig, ctx, fig_size, color, font=th.title_font, bold=True, spacing=90), anchor="b",
               name="Stat Figure")
        c.text((x + pad, top + 0.25 + fig_h + 0.2, inner, label_h + 0.1),
               _md_p(label, ctx, label_size, th.text, strong=th.title), name="Stat Label")
    return _finish(c, ctx)


def _steps_slide(slide: Slide, ctx: _Ctx) -> str | None:
    th = ctx.th
    groups = step_groups(slide.items)
    n = len(groups)
    parts = []
    for text, extra in groups:
        lead, rest = split_lead(text)
        desc = " ".join(x for x in [rest] + [e.text for e in extra] if x) if lead else " ".join(e.text for e in extra)
        parts.append((lead or text, desc))
    c = _Canvas()
    _title(c, ctx, slide.title)
    circle_fill, circle_text = th.accent, th.on_accent
    horizontal = n <= 4
    if horizontal:
        cw = CW / n
        inner = cw - 0.4
        title_size = _fit_block([p[0] for p in parts], (22, 20, 18, 17, 16), inner, 0.9, th.title_font, th.title_bold)
        desc_size = _fit_block([p[1] for p in parts if p[1]] or ["x"], (18, 17, 16, 15, 14, 13), inner, 1.9,
                               th.body_font)
        if title_size is None or desc_size is None:
            horizontal = False
    if horizontal:
        d = 0.66
        cy = BODY_TOP + 0.35
        c.rect((MX + cw / 2, cy + d / 2 - 0.015, cw * (n - 1), 0.03), th.line, name="Step Line")
        title_h = max(_text_h(p[0], title_size, inner, th.title_font, th.title_bold) for p in parts)
        for k, (lead, desc) in enumerate(parts):
            cx = MX + k * cw + cw / 2
            c.rect((cx - d / 2, cy, d, d), circle_fill, geom="ellipse", name="Step Dot")
            c.text((cx - d / 2, cy, d, d),
                   _p(_runs_xml([Run(str(k + 1))], ctx.lg, 18, circle_text, font=th.title_font, bold=True), ctx.lg,
                      18, circle_text, th.title_font, _ppr("ctr")), anchor="ctr", name="Step Number")
            ty = cy + d + 0.3
            c.text((cx - inner / 2, ty, inner, title_h + 0.05),
                   _md_p(lead, ctx, title_size, th.title, font=th.title_font, bold=th.title_bold, align="ctr",
                         spacing=95), name="Step Title")
            if desc:
                c.text((cx - inner / 2, ty + title_h + 0.12, inner, BODY_BOTTOM - ty - title_h - 0.12),
                       _md_p(desc, ctx, desc_size, th.text, align="ctr", spacing=105, strong=th.title),
                       name="Step Text")
        return _finish(c, ctx)
    # Dọc: mỗi bước một hàng (số tròn bên trái, tên bước + mô tả bên phải).
    row_h = (BODY_BOTTOM - BODY_TOP) / n
    d = min(0.52, row_h - 0.16)
    text_w = CW - d - 0.35
    lines = [f"**{lead}** — {desc}" if desc else f"**{lead}**" for lead, desc in parts]
    size = None
    for s in (20, 18, 17, 16, 15, 14, 13, 12):
        if all(_text_h(t, s, text_w, th.body_font) <= row_h - 0.08 for t in lines):
            size = s
            break
    if size is None:
        return None
    for k, line in enumerate(lines):
        y = BODY_TOP + k * row_h
        c.rect((MX, y + (row_h - d) / 2, d, d), circle_fill, geom="ellipse", name="Step Dot")
        c.text((MX, y + (row_h - d) / 2, d, d),
               _p(_runs_xml([Run(str(k + 1))], ctx.lg, 15, circle_text, font=th.title_font, bold=True), ctx.lg, 15,
                  circle_text, th.title_font, _ppr("ctr")), anchor="ctr", name="Step Number")
        c.text((MX + d + 0.35, y, text_w, row_h), _md_p(line, ctx, size, th.text, strong=th.title, spacing=105),
               anchor="ctr", name="Step Text")
        if k < n - 1:
            c.rect((MX + d / 2 - 0.012, y + (row_h + d) / 2, 0.024, row_h - d), th.line, name="Step Line")
    return _finish(c, ctx)


_QUOTE_OPEN = "\"“«„「『"


def _statement_slide(slide: Slide, ctx: _Ctx) -> str:
    th = ctx.th
    text = slide.items[0].text
    quoted = _plain(text)[:1] in _QUOTE_OPEN
    c = _Canvas()
    _title(c, ctx, slide.title, sizes=(26, 24, 22, 20), max_lines=1)
    box = (MX + 0.85, BODY_TOP - 0.05, CW - 1.4, BODY_BOTTOM - BODY_TOP - 0.2)
    size = _fit_block([text], STATEMENT_SIZES, box[2], box[3], th.title_font, th.title_bold) or STATEMENT_SIZES[-1]
    if quoted:
        c.text((MX - 0.05, BODY_TOP - 0.45, 1.2, 1.4),
               _p(_runs_xml([Run("“")], ctx.lg, 110, th.accent, font="Georgia", bold=True), ctx.lg, 110, th.accent,
                  "Georgia"), name="Quote Mark")
    else:
        c.rect((MX, BODY_TOP + 0.25, 0.09, min(2.6, box[3] - 0.5)), th.accent, name="Accent Bar")
    c.text(box, _md_p(text, ctx, size, th.title, font=th.title_font, bold=th.title_bold, spacing=104,
                      strong=th.accent), anchor="ctr", name="Statement")
    return _finish(c, ctx)


def _section_colors(th: Theme) -> tuple[str, str, float | None]:
    """(màu tên phần, màu số thứ tự phần, độ trong của số) trên nền trang chuyển phần."""
    if th.base == "clean":                  # nền màu nhấn
        return th.on_accent, th.on_accent, 0.55
    if th.base == "vivid":                  # nền dải màu
        return th.cover_title, th.cover_title, 0.6
    return th.cover_title, th.accent, None


def _section_slide(slide: Slide, ctx: _Ctx) -> str:
    th = ctx.th
    ctx.sections += 1
    c = _Canvas()
    color, num_color, alpha = _section_colors(th)
    num = f'<a:r>{ctx.lg.rpr(88, num_color, font=th.title_font, bold=True, alpha=alpha)}<a:t>{ctx.sections:02d}</a:t></a:r>'
    c.text((MX, 1.45, 6, 1.7), _p(num, ctx.lg, 88, num_color, th.title_font), anchor="b", name="Section Number")
    _title(c, ctx, slide.title, (MX, 3.35, CW - 1.5, 2.3), SECTION_SIZES, max_lines=3, color=color)
    return _sld(c, _section_bg(th))


def _section_bg(th: Theme) -> str:
    if th.base == "clean":
        return _bg(th.accent)
    return _cover_bg(th)


def _cover_slide(title: str, subtitle: list[str], ctx: _Ctx) -> str:
    th = ctx.th
    c = _Canvas()
    box = COVER_TITLE if th.base == "clean" else (MX, 1.45, 10.4, 3.15)
    text, size = _fit_title(title, COVER_SIZES, box[2], box[3], 3, th.title_font, th.title_bold)
    para = _p(_runs_xml(inline_runs(text), ctx.lg, size, th.cover_title, font=th.title_font, bold=th.title_bold),
              ctx.lg, size, th.cover_title, th.title_font, _ppr("l", 0, 92))
    c.text(box, para, ph='<p:ph type="ctrTitle"/>', anchor="b", name="Title")
    sub = "".join(
        _p(_runs_xml([Run(line)], ctx.lg, 18 if i == 0 else 13, th.cover_text, font=th.body_font,
                     bold=i == 0 and th.base != "editorial"), ctx.lg, 18 if i == 0 else 13, th.cover_text,
           th.body_font, _ppr("l", 0 if i == 0 else 5))
        for i, line in enumerate(subtitle)) or _p("", ctx.lg, 18, th.cover_text, th.body_font)
    sub_x = MX + (0.42 if th.base == "editorial" else 0)
    c.text((sub_x, COVER_SUB_Y, (7.6 if th.base == "clean" else 10.4) - (sub_x - MX), 1.2), sub,
           ph='<p:ph type="subTitle" idx="1"/>', name="Subtitle")
    return _sld(c)


def _sources_slides(lines: list[str], ctx: _Ctx) -> list[str]:
    out = []
    items = [Item(line) for line in lines]
    for part, size in _split(items, SOURCE_SIZES, BODY_BOX, ctx.th.body_font):
        ctx.number += 1
        out.append(_bullets_slide(Slide(CHROME[ctx.lang]["sources"]), part, size, ctx))
    return out


def render_slides(deck: Deck, ctx: _Ctx) -> list[tuple[str, int, int]]:
    """Mỗi trang nội dung -> [(xml, số thứ tự bố cục, chỉ số trang trong deck)] (trang quá nhiều chữ tách làm nhiều)."""
    out: list[tuple[str, int, int]] = []
    # Tên phần chỉ ghi phía trên tiêu đề khi bản trình bày chia từ hai phần trở lên (một phần thì nhãn đó dính cả vào
    # trang kết luận, gây hiểu nhầm).
    labelled = sum(1 for s in deck.slides if not s.items) >= 2
    for idx, s in enumerate(deck.slides):
        kind = slide_layout(s)
        ctx.number += 1
        if kind == "section":
            ctx.section = s.title if labelled else ""
            out.append((_section_slide(s, ctx), L_SECTION, idx))
            continue
        xml = None
        if kind == "cards":
            xml = _cards_slide(s, ctx)
        elif kind == "stats":
            xml = _stats_slide(s, ctx)
        elif kind == "steps":
            xml = _steps_slide(s, ctx)
        elif kind == "statement":
            xml = _statement_slide(s, ctx)
        if xml is not None:
            out.append((xml, L_TITLE_ONLY, idx))
            continue
        # Gạch đầu dòng (hoặc thẻ / con số / các bước quá nhiều chữ): trang ít ý, ngắn -> xen kẽ kiểu tiêu đề cột trái.
        items = s.items
        ctx.bullets_seen += 1
        size = fit_size(items, SPLIT_SIZES, SPLIT_BODY, ctx.th.body_font)
        if ctx.bullets_seen % 2 == 0 and size is not None and len(items) <= 5 and len(_plain(s.title)) <= 70:
            out.append((_split_slide(s, items, size, ctx), L_SPLIT, idx))
            continue
        for i, (items_part, size) in enumerate(_split(items, BODY_SIZES, BODY_BOX, ctx.th.body_font)):
            if i:
                ctx.number += 1
            out.append((_bullets_slide(s, items_part, size, ctx), L_CONTENT, idx))
    return out


# ------------------------------------------------------------------ ghi chú người trình bày

def _notes_slide(lines: list[str], lg: _Lang) -> str:
    paras = "".join(_p(_runs_xml(inline_runs(line), lg, 12, "000000", font="Arial"), lg, 12, "000000", "Arial")
                    for line in lines)
    return (f'{XML_HEAD}<p:notes {NS}><p:cSld><p:spTree>{_TREE_HEAD}'
            '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Slide Image Placeholder 1"/><p:cNvSpPr><a:spLocks noGrp="1" '
            'noRot="1" noChangeAspect="1"/></p:cNvSpPr><p:nvPr><p:ph type="sldImg"/></p:nvPr></p:nvSpPr>'
            '<p:spPr/></p:sp>'
            '<p:sp><p:nvSpPr><p:cNvPr id="3" name="Notes Placeholder 2"/><p:cNvSpPr><a:spLocks noGrp="1"/>'
            '</p:cNvSpPr><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr><p:spPr/>'
            f'<p:txBody><a:bodyPr/><a:lstStyle/>{paras}</p:txBody></p:sp>'
            '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>')


def _notes_master() -> str:
    lg = _Lang("en")
    img = ('<p:sp><p:nvSpPr><p:cNvPr id="2" name="Slide Image Placeholder 1"/><p:cNvSpPr><a:spLocks noGrp="1" '
           'noRot="1" noChangeAspect="1"/></p:cNvSpPr><p:nvPr><p:ph type="sldImg" idx="2"/></p:nvPr></p:nvSpPr>'
           '<p:spPr><a:xfrm><a:off x="685800" y="1143000"/><a:ext cx="5486400" cy="3086100"/></a:xfrm>'
           '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln w="12700"><a:solidFill>'
           '<a:prstClr val="black"/></a:solidFill></a:ln></p:spPr></p:sp>')
    body = ('<p:sp><p:nvSpPr><p:cNvPr id="3" name="Notes Placeholder 2"/><p:cNvSpPr><a:spLocks noGrp="1"/>'
            '</p:cNvSpPr><p:nvPr><p:ph type="body" sz="quarter" idx="3"/></p:nvPr></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="685800" y="4400550"/><a:ext cx="5486400" cy="3600450"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
            f'<p:txBody><a:bodyPr vert="horz" lIns="91440" tIns="45720" rIns="91440" bIns="45720" rtlCol="0"/>'
            f'<a:lstStyle/>{_p("", lg, 12, "000000", "Arial")}</p:txBody></p:sp>')
    style = ('<p:notesStyle><a:lvl1pPr marL="0" algn="l" defTabSz="914400" rtl="0" eaLnBrk="1" latinLnBrk="0" '
             'hangingPunct="1"><a:defRPr sz="1200" kern="1200"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill>'
             '<a:latin typeface="+mn-lt"/><a:ea typeface="+mn-ea"/><a:cs typeface="+mn-cs"/></a:defRPr></a:lvl1pPr>'
             '</p:notesStyle>')
    return (f'{XML_HEAD}<p:notesMaster {NS}><p:cSld>{_bg("FFFFFF")}<p:spTree>{_TREE_HEAD}{img}{body}</p:spTree>'
            f'</p:cSld><p:clrMap {_CLR_MAP}/>{style}</p:notesMaster>')


# ------------------------------------------------------------------ theme, master, layout

def _theme_xml(name: str, th: Theme) -> str:
    def font(tag: str, latin: str) -> str:
        return (f'<a:{tag}><a:latin typeface="{latin}"/><a:ea typeface=""/><a:cs typeface=""/>'
                f'<a:font script="Hans" typeface="{EA_FONT}"/><a:font script="Hant" typeface="Microsoft JhengHei"/>'
                f'<a:font script="Jpan" typeface="Yu Gothic"/><a:font script="Hang" typeface="Malgun Gothic"/>'
                f'</a:{tag}>')

    def lines() -> str:
        return "".join(f'<a:ln w="{w}" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/>'
                       f'</a:solidFill><a:prstDash val="solid"/><a:miter lim="800000"/></a:ln>'
                       for w in (6350, 12700, 19050))

    # dk1/dk2 luôn là màu tối, lt1/lt2 màu sáng; theme nền tối đảo bản đồ màu ở master (_clr_map).
    if _is_dark(th):
        dk1, lt1, dk2, lt2 = th.bg, th.title, th.surface, th.text
    else:
        dk1, lt1, dk2, lt2 = th.title, th.bg, th.text, th.surface
    colors = (("dk1", dk1), ("lt1", lt1), ("dk2", dk2), ("lt2", lt2), ("accent1", th.accent),
              ("accent2", th.accent2), ("accent3", th.muted), ("accent4", th.cover_bg), ("accent5", th.line),
              ("accent6", th.title), ("hlink", th.accent), ("folHlink", th.accent2))
    clr = "".join(f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>' for k, v in colors)
    fills = ('<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
             '<a:solidFill><a:schemeClr val="phClr"><a:tint val="50000"/></a:schemeClr></a:solidFill>'
             '<a:solidFill><a:schemeClr val="phClr"><a:shade val="80000"/></a:schemeClr></a:solidFill>')
    return (f'{XML_HEAD}<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="{_x(name)}">'
            f'<a:themeElements><a:clrScheme name="ResearchBook">{clr}</a:clrScheme>'
            f'<a:fontScheme name="ResearchBook">{font("majorFont", th.title_font)}{font("minorFont", th.body_font)}'
            '</a:fontScheme>'
            f'<a:fmtScheme name="ResearchBook"><a:fillStyleLst>{fills}</a:fillStyleLst>'
            f'<a:lnStyleLst>{lines()}</a:lnStyleLst>'
            '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/>'
            '</a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
            f'<a:bgFillStyleLst>{fills}</a:bgFillStyleLst></a:fmtScheme></a:themeElements>'
            '<a:objectDefaults/><a:extraClrSchemeLst/></a:theme>')


_CLR_MAP = ('bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" '
            'accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"')
_CLR_MAP_DARK = ('bg1="dk1" tx1="lt1" bg2="dk2" tx2="lt2" accent1="accent1" accent2="accent2" accent3="accent3" '
                 'accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"')


def _is_dark(th: Theme) -> bool:
    return luminance(th.bg) < 0.2


def _lvl(n: int, size: int, color: str, bullet: bool, th: Theme) -> str:
    mar = BULLET_INDENT_PT * 12700 * (n + 1) if bullet else 0
    bu = (f'<a:buClr><a:srgbClr val="{th.accent}"/></a:buClr><a:buFont typeface="Arial"/><a:buChar char="•"/>'
          if bullet else "<a:buNone/>")
    ind = f' marL="{mar}" indent="-{BULLET_INDENT_PT * 12700}"' if bullet else ' marL="0" indent="0"'
    return (f'<a:lvl{n + 1}pPr{ind} algn="l" defTabSz="914400" rtl="0" eaLnBrk="1" latinLnBrk="0" '
            f'hangingPunct="1"><a:lnSpc><a:spcPct val="108000"/></a:lnSpc><a:spcBef><a:spcPts val="1000"/></a:spcBef>'
            f'{bu}<a:defRPr sz="{size * 100}" kern="1200"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
            '<a:latin typeface="+mn-lt"/><a:ea typeface="+mn-ea"/><a:cs typeface="+mn-cs"/></a:defRPr>'
            f'</a:lvl{n + 1}pPr>')


def _master(ctx: _Ctx) -> str:
    th, lg = ctx.th, ctx.lg
    c = _Canvas()
    c.text(TITLE_BOX, _p(f'<a:r>{lg.rpr(font=th.title_font)}<a:t>Title</a:t></a:r>', lg, 32, th.title,
                         th.title_font), ph='<p:ph type="title"/>', name="Title Placeholder")
    c.text(BODY_BOX, _p(f'<a:r>{lg.rpr(font=th.body_font)}<a:t>Text</a:t></a:r>', lg, 22, th.text, th.body_font,
                        '<a:pPr lvl="0"/>'), ph='<p:ph type="body" idx="1"/>', name="Text Placeholder")
    title_style = ('<p:titleStyle><a:lvl1pPr algn="l" defTabSz="914400" rtl="0" eaLnBrk="1" latinLnBrk="0" '
                   'hangingPunct="1"><a:lnSpc><a:spcPct val="92000"/></a:lnSpc><a:spcBef><a:spcPct val="0"/>'
                   f'</a:spcBef><a:buNone/><a:defRPr sz="3200" b="{1 if th.title_bold else 0}" kern="1200">'
                   f'<a:solidFill><a:srgbClr val="{th.title}"/></a:solidFill><a:latin typeface="+mj-lt"/>'
                   '<a:ea typeface="+mj-ea"/><a:cs typeface="+mj-cs"/></a:defRPr></a:lvl1pPr></p:titleStyle>')
    body_style = "<p:bodyStyle>" + "".join(_lvl(i, 22 if i == 0 else 20, th.text, True, th) for i in range(3)) + \
        "</p:bodyStyle>"
    other_style = "<p:otherStyle>" + _lvl(0, 18, th.text, False, th) + "</p:otherStyle>"
    ids = "".join(f'<p:sldLayoutId id="{2147483648 + i}" r:id="rId{i}"/>' for i in LAYOUT_NAMES)
    clr_map = _CLR_MAP_DARK if _is_dark(th) else _CLR_MAP
    return (f'{XML_HEAD}<p:sldMaster {NS}><p:cSld>{_bg(th.bg)}<p:spTree>{_TREE_HEAD}{"".join(c.shapes)}</p:spTree>'
            f'</p:cSld><p:clrMap {clr_map}/><p:sldLayoutIdLst>{ids}</p:sldLayoutIdLst>'
            f'<p:txStyles>{title_style}{body_style}{other_style}</p:txStyles></p:sldMaster>')


def _footer(c: _Canvas, ctx: _Ctx) -> None:
    """Chân trang của layout: tên bản trình bày (trái). Số trang nằm ở từng trang (_finish)."""
    th, lg = ctx.th, ctx.lg
    text, _ = _fit_title(_plain(ctx.deck_title), (10,), 7.5, FOOT_H, 1, th.body_font, False)
    c.text((MX, FOOT_Y, 7.5, FOOT_H),
           _p(_runs_xml([Run(text)], lg, 10, th.muted, font=th.body_font, italic=th.base == "editorial"), lg, 10,
              th.muted, th.body_font), anchor="ctr", user_drawn=True, name="Deck Title")


def _decor_content(c: _Canvas, ctx: _Ctx, split: bool = False) -> None:
    """Trang trí chung của trang nội dung theo kiểu theme (nằm ở layout, không lẫn vào chữ của trang)."""
    th = ctx.th
    if split:
        c.rect((0, 0, SPLIT_W, H), th.surface, name="Side Panel")
    if th.base == "midnight":
        c.rect((W - 3.3, -2.3, 5.2, 5.2), th.accent, alpha=0.07, geom="ellipse", name="Glow")
        c.rect((W - 1.6, -0.9, 2.6, 2.6), th.accent2, alpha=0.08, geom="ellipse", name="Glow")
    if th.base == "vivid":
        c.rect((0, 0, 0.16, H), grad=(th.accent, th.accent2, 90.0), name="Accent Strip")
    if th.base == "editorial":
        if not split:
            c.rect((MX, 2.02, CW, 0.012), th.title, name="Title Rule")
        c.rect((MX, FOOT_Y - 0.06, CW, 0.008), th.line, name="Footer Rule")
    else:
        color = th.accent2 if th.base == "vivid" else th.accent
        y = 0.52 if not split else 0.72
        c.rect((MX, y, 0.55, 0.06), color, name="Accent Bar")


def _layout(kind: int, ctx: _Ctx) -> str:
    th, lg = ctx.th, ctx.lg
    c = _Canvas()
    bg = ""
    if kind == L_COVER:
        bg = _cover_bg(th)
        _decor_cover(c, ctx)
        c.text(COVER_TITLE, _p("", lg, 44, th.cover_title, th.title_font), ph='<p:ph type="ctrTitle"/>', anchor="b",
               name="Title")
        c.text((MX, COVER_SUB_Y, 7.6, 1.2), _p("", lg, 18, th.cover_text, th.body_font),
               ph='<p:ph type="subTitle" idx="1"/>', name="Subtitle")
    elif kind == L_SECTION:
        bg = _section_bg(th)
        _decor_section(c, ctx)
        c.text((MX, 3.35, CW - 1.5, 2.3), _p("", lg, 40, th.cover_title, th.title_font), ph='<p:ph type="title"/>',
               name="Title")
    else:
        split = kind == L_SPLIT
        _decor_content(c, ctx, split)
        _footer(c, ctx)
        c.text(SPLIT_TITLE if split else TITLE_BOX, _p("", lg, 32, th.title, th.title_font),
               ph='<p:ph type="title"/>', name="Title")
        if kind != L_TITLE_ONLY:
            c.text(SPLIT_BODY if split else BODY_BOX, _p("", lg, 22, th.text, th.body_font), ph='<p:ph idx="1"/>',
                   name="Content")
    ltype, lname = LAYOUT_NAMES[kind]
    return (f'{XML_HEAD}<p:sldLayout {NS} type="{ltype}" preserve="1"><p:cSld name="{lname}">{bg}'
            f'<p:spTree>{_TREE_HEAD}{"".join(c.shapes)}</p:spTree></p:cSld>'
            '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>')


def _brand(c: _Canvas, ctx: _Ctx, color: str, x: float = MX, y: float = FOOT_Y) -> None:
    c.text((x, y, 4, FOOT_H), _p(_runs_xml([Run("ResearchBook")], ctx.lg, 10, color, font=ctx.th.body_font,
                                           bold=True, spc=80), ctx.lg, 10, color, ctx.th.body_font),
           anchor="ctr", user_drawn=True, name="Brand")


def _decor_cover(c: _Canvas, ctx: _Ctx) -> None:
    th = ctx.th
    if th.base == "clean":
        c.rect((8.85, 0, W - 8.85, H), th.accent, name="Color Block")
        c.rect((9.55, 1.05, 3.4, 3.4), None, geom="ellipse", line="FFFFFF", line_w=1.5, name="Ring")
        c.rect((10.9, 3.65, 1.6, 1.6), th.accent2, alpha=0.9, geom="ellipse", name="Dot")
        c.rect((9.25, 5.6, 0.55, 0.55), "FFFFFF", alpha=0.35, geom="ellipse", name="Dot")
        c.rect((MX, 1.2, 0.55, 0.06), th.accent, name="Accent Bar")
        _brand(c, ctx, th.muted)
    elif th.base == "midnight":
        c.rect((7.6, -2.6, 7.6, 7.6), th.accent, alpha=0.16, geom="ellipse", name="Glow")
        c.rect((10.2, 3.4, 4.6, 4.6), th.accent2, alpha=0.14, geom="ellipse", name="Glow")
        c.rect((11.3, 0.9, 0.9, 0.9), None, geom="ellipse", line=th.accent, line_w=1.25, name="Ring")
        c.rect((MX, 1.1, 0.7, 0.06), th.accent, name="Accent Bar")
        _brand(c, ctx, th.cover_text)
    elif th.base == "editorial":
        c.rect((MX, 0.62, CW, 0.05), th.title, name="Top Rule")
        c.rect((MX, 0.76, CW, 0.012), th.title, name="Top Rule Thin")
        c.rect((MX, 6.72, CW, 0.012), th.title, name="Bottom Rule")
        c.rect((MX, COVER_SUB_Y + 0.08, 0.2, 0.2), th.accent, name="Accent Square")
        _brand(c, ctx, th.muted, y=0.86)
    else:  # vivid
        c.rect((8.4, -1.6, 6.4, 6.4), "FFFFFF", alpha=0.1, geom="ellipse", name="Circle")
        c.rect((6.9, 4.1, 3.6, 3.6), "FFFFFF", alpha=0.08, geom="ellipse", name="Circle")
        c.rect((11.2, 4.7, 1.3, 1.3), "FFFFFF", alpha=0.16, geom="ellipse", name="Circle")
        c.rect((MX, 1.1, 0.7, 0.07), "FFFFFF", name="Accent Bar")
        _brand(c, ctx, th.cover_text)


def _decor_section(c: _Canvas, ctx: _Ctx) -> None:
    th = ctx.th
    if th.base == "clean":
        c.rect((9.6, 1.4, 4.6, 4.6), None, geom="ellipse", line="FFFFFF", line_w=1.5, name="Ring")
        c.rect((11.6, 4.6, 1.5, 1.5), "FFFFFF", alpha=0.18, geom="ellipse", name="Dot")
    elif th.base == "midnight":
        c.rect((8.4, -1.5, 6.4, 6.4), th.accent, alpha=0.13, geom="ellipse", name="Glow")
    elif th.base == "editorial":
        c.rect((MX, 0.62, CW, 0.05), th.title, name="Top Rule")
        c.rect((MX, 3.2, 1.2, 0.05), th.accent, name="Accent Rule")
    else:
        c.rect((8.8, -1.2, 6.0, 6.0), "FFFFFF", alpha=0.1, geom="ellipse", name="Circle")
        c.rect((10.9, 4.6, 1.6, 1.6), "FFFFFF", alpha=0.14, geom="ellipse", name="Circle")


def _rels(items: list[tuple[str, str]]) -> str:
    body = "".join(f'<Relationship Id="rId{i}" Type="{REL}/{kind}" Target="{target}"/>'
                   for i, (kind, target) in enumerate(items, start=1))
    return (f'{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'{body}</Relationships>')


# ------------------------------------------------------------------ dựng cả gói

def _date_label(iso: str | None, lang: str) -> str:
    try:
        when = datetime.fromisoformat((iso or "").replace("Z", "+00:00")).astimezone()
    except ValueError:
        when = datetime.now().astimezone()
    d, m, y = when.day, when.month, when.year
    return {"en": f"{MONTHS_EN[m - 1]} {d}, {y}", "zh": f"{y}年{m}月{d}日", "de": f"{d}.{m:02d}.{y}"}.get(
        lang, f"{d:02d}/{m:02d}/{y}")


def _source_lines(order: list[int], by_n: dict[int, dict], lang: str) -> list[str]:
    """Các nguồn được trích theo thứ tự xuất hiện: "Tên nguồn, tr. 3, 5" (gộp các trang của cùng một nguồn)."""
    fmt, sep = PAGES[lang]
    groups: dict[tuple[str, str], list[str]] = {}
    for n in order:
        c = by_n.get(n)
        if c is None:
            continue
        title = str(c.get("source_title") or "?")
        pages = groups.setdefault((c.get("source_id") or title, title), [])
        label = str(c.get("page_label") or "").strip()
        if label and label not in pages:
            pages.append(label)

    def natural(p: str):
        m = re.match(r"\d+", p)
        return (0, int(m.group()), p) if m else (1, 0, p)

    return [title + (fmt.format(pages=sep.join(sorted(pages, key=natural))) if pages else "")
            for (_, title), pages in groups.items()]


def _note_sources(cited: list[int], by_n: dict[int, dict], lang: str) -> str | None:
    lines = _source_lines(list(dict.fromkeys(cited)), by_n, lang)
    return f"{CHROME[lang]['sources']}: " + "; ".join(lines) if lines else None


def build_pptx(note: dict, notebook_title: str | None = None, lang: str | None = None,
               theme: Theme | dict | str | None = None) -> bytes:
    """Ghi chú Bản trình bày -> nội dung tệp .pptx. Không có trang chiếu nào -> DeckError.
    theme: Theme / meta["deck_theme"] / mã mẫu; None -> lựa chọn lưu trong meta của ghi chú (mặc định "clean")."""
    lang = lang if lang in LANGS else export_lang(note)
    lg = _Lang(lang)
    if not isinstance(theme, Theme):
        meta = note.get("meta") if isinstance(note.get("meta"), dict) else {}
        theme = resolve_theme(theme if theme is not None else meta.get("deck_theme"))
    citations = [c for c in (note.get("citations") or []) if isinstance(c.get("n"), int)]
    by_n = {int(c["n"]): c for c in citations}
    fallback = str(note.get("title") or "").rsplit(" · ", 1)[0]
    deck = parse_deck(note.get("content") or "", set(by_n), fallback)
    ctx = _Ctx(theme, lg, lang, deck.title)

    # (xml của trang, bố cục, ghi chú người trình bày)
    slides: list[tuple[str, int, list[str]]] = []
    subtitle = [x for x in (notebook_title, _date_label(note.get("created_at") or note.get("updated_at"), lang)) if x]
    slides.append((_cover_slide(deck.title, subtitle, ctx), L_COVER, deck.cover_notes))
    order: list[int] = []
    first_of: set[int] = set()
    for xml, layout, idx in render_slides(deck, ctx):
        s = deck.slides[idx]
        notes: list[str] = []
        if idx not in first_of:
            first_of.add(idx)
            order += s.cited
            src = _note_sources(s.cited, by_n, lang)
            notes = s.notes + ([src] if src else [])
        slides.append((xml, layout, notes))
    lines = _source_lines(list(dict.fromkeys(order)), by_n, lang)
    if lines:
        ctx.section = ""
        for xml in _sources_slides(lines, ctx):
            slides.append((xml, L_CONTENT, []))

    has_notes = any(notes for _, _, notes in slides)
    files: dict[str, str] = {}
    ct = [("/ppt/presentation.xml", f"{CT}.presentation.main+xml"),
          ("/ppt/slideMasters/slideMaster1.xml", f"{CT}.slideMaster+xml"),
          *((f"/ppt/slideLayouts/slideLayout{i}.xml", f"{CT}.slideLayout+xml") for i in LAYOUT_NAMES),
          ("/ppt/theme/theme1.xml", "application/vnd.openxmlformats-officedocument.theme+xml"),
          ("/ppt/presProps.xml", f"{CT}.presProps+xml"),
          ("/ppt/viewProps.xml", f"{CT}.viewProps+xml"),
          ("/ppt/tableStyles.xml", f"{CT}.tableStyles+xml"),
          ("/docProps/core.xml", "application/vnd.openxmlformats-package.core-properties+xml"),
          ("/docProps/app.xml", "application/vnd.openxmlformats-officedocument.extended-properties+xml")]

    pres_rels = [("slideMaster", "slideMasters/slideMaster1.xml")]
    sld_ids = []
    notes_count = 0
    for i, (xml, layout, notes) in enumerate(slides, start=1):
        files[f"ppt/slides/slide{i}.xml"] = xml
        ct.append((f"/ppt/slides/slide{i}.xml", f"{CT}.slide+xml"))
        rels = [("slideLayout", f"../slideLayouts/slideLayout{layout}.xml")]
        if notes:
            notes_count += 1
            rels.append(("notesSlide", f"../notesSlides/notesSlide{i}.xml"))
            files[f"ppt/notesSlides/notesSlide{i}.xml"] = _notes_slide(notes, lg)
            files[f"ppt/notesSlides/_rels/notesSlide{i}.xml.rels"] = _rels(
                [("notesMaster", "../notesMasters/notesMaster1.xml"), ("slide", f"../slides/slide{i}.xml")])
            ct.append((f"/ppt/notesSlides/notesSlide{i}.xml", f"{CT}.notesSlide+xml"))
        files[f"ppt/slides/_rels/slide{i}.xml.rels"] = _rels(rels)
        pres_rels.append(("slide", f"slides/slide{i}.xml"))
        sld_ids.append(f'<p:sldId id="{255 + i}" r:id="rId{len(pres_rels)}"/>')
    notes_master_lst = ""
    if has_notes:
        pres_rels.append(("notesMaster", "notesMasters/notesMaster1.xml"))
        notes_master_lst = f'<p:notesMasterIdLst><p:notesMasterId r:id="rId{len(pres_rels)}"/></p:notesMasterIdLst>'
        files["ppt/notesMasters/notesMaster1.xml"] = _notes_master()
        files["ppt/notesMasters/_rels/notesMaster1.xml.rels"] = _rels([("theme", "../theme/theme2.xml")])
        files["ppt/theme/theme2.xml"] = _theme_xml("ResearchBook Notes", resolve_theme("clean"))
        ct += [("/ppt/notesMasters/notesMaster1.xml", f"{CT}.notesMaster+xml"),
               ("/ppt/theme/theme2.xml", "application/vnd.openxmlformats-officedocument.theme+xml")]
    pres_rels += [("presProps", "presProps.xml"), ("viewProps", "viewProps.xml"), ("theme", "theme/theme1.xml"),
                  ("tableStyles", "tableStyles.xml")]

    default_style = ("<p:defaultTextStyle>" + "".join(
        f'<a:lvl{i + 1}pPr marL="{i * 457200}" algn="l" defTabSz="914400" rtl="0" eaLnBrk="1" latinLnBrk="0" '
        f'hangingPunct="1"><a:defRPr sz="1800" kern="1200"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill>'
        f'<a:latin typeface="+mn-lt"/><a:ea typeface="+mn-ea"/><a:cs typeface="+mn-cs"/></a:defRPr></a:lvl{i + 1}pPr>'
        for i in range(3)) + "</p:defaultTextStyle>")
    files["ppt/presentation.xml"] = (
        f'{XML_HEAD}<p:presentation {NS} saveSubsetFonts="1">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'{notes_master_lst}<p:sldIdLst>{"".join(sld_ids)}</p:sldIdLst>'
        f'<p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}"/><p:notesSz cx="6858000" cy="9144000"/>'
        f'{default_style}</p:presentation>')
    files["ppt/_rels/presentation.xml.rels"] = _rels(pres_rels)
    files["ppt/slideMasters/slideMaster1.xml"] = _master(ctx)
    files["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = _rels(
        [*(("slideLayout", f"../slideLayouts/slideLayout{i}.xml") for i in LAYOUT_NAMES),
         ("theme", "../theme/theme1.xml")])
    for i in LAYOUT_NAMES:
        files[f"ppt/slideLayouts/slideLayout{i}.xml"] = _layout(i, ctx)
        files[f"ppt/slideLayouts/_rels/slideLayout{i}.xml.rels"] = _rels(
            [("slideMaster", "../slideMasters/slideMaster1.xml")])
    files["ppt/theme/theme1.xml"] = _theme_xml(theme.name or "ResearchBook", theme)
    files["ppt/presProps.xml"] = f"{XML_HEAD}<p:presentationPr {NS}/>"
    files["ppt/viewProps.xml"] = (f'{XML_HEAD}<p:viewPr {NS}><p:normalViewPr><p:restoredLeft sz="15620"/>'
                                  '<p:restoredTop sz="94660"/></p:normalViewPr><p:gridSpacing cx="76200" cy="76200"/>'
                                  '</p:viewPr>')
    files["ppt/tableStyles.xml"] = (f'{XML_HEAD}<a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/'
                                    'drawingml/2006/main" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>')
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    files["docProps/core.xml"] = (
        f'{XML_HEAD}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/'
        'core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f'<dc:title>{_x(_plain(deck.title)[:255])}</dc:title><dc:creator>ResearchBook</dc:creator>'
        f'<cp:lastModifiedBy>ResearchBook</cp:lastModifiedBy><cp:revision>1</cp:revision>'
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified>'
        f'<dc:language>{lg.code}</dc:language></cp:coreProperties>')
    files["docProps/app.xml"] = (
        f'{XML_HEAD}<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        '<Application>ResearchBook</Application><PresentationFormat>Widescreen</PresentationFormat>'
        f'<Slides>{len(slides)}</Slides><Notes>{notes_count}</Notes><HiddenSlides>0</HiddenSlides>'
        '<Company>ResearchBook</Company><AppVersion>16.0000</AppVersion></Properties>')
    files["_rels/.rels"] = (
        f'{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{REL}/officeDocument" Target="ppt/presentation.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/'
        'core-properties" Target="docProps/core.xml"/>'
        f'<Relationship Id="rId3" Type="{REL}/extended-properties" Target="docProps/app.xml"/></Relationships>')
    types = "".join(f'<Override PartName="{name}" ContentType="{kind}"/>' for name, kind in ct)
    content_types = (
        f'{XML_HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        f'<Default Extension="xml" ContentType="application/xml"/>{types}</Types>')

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", files.pop("_rels/.rels"))
        for name in sorted(files):
            z.writestr(name, files[name])
    return buf.getvalue()
