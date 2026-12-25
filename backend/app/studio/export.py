"""Xuất ghi chú ra Markdown (.md) và văn bản thuần (.txt): giữ [n] trong bài và thêm mục "Nguồn trích dẫn" ở cuối.
Word (.docx): studio/docx_export.py; PowerPoint (.pptx, chỉ Bản trình bày): studio/pptx_export.py - dùng chung
export_doc() / chữ khung ở đây.

Phần khung của file (loại ghi chú, "Cập nhật", "Nguồn trích dẫn", "Xuất từ ResearchBook") viết cùng ngôn ngữ với
NỘI DUNG ghi chú (vi / en / fr / zh / es / de), không theo ngôn ngữ giao diện: xem export_lang().
"""

from __future__ import annotations

# i18n-ignore-file: nội dung file Markdown xuất ra (như nội dung ghi chú), tên file mặc định - không phải chữ giao diện.

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from ..services.langdetect import detect
from ..services.textcut import cut_text
from .mdblocks import display_width, parse_blocks, plain, strip_title

LANGS = ("vi", "en", "fr", "zh", "es", "de")

KIND_LABELS: dict[str, dict[str, str]] = {
    "vi": {
        "manual": "Ghi chú",
        "chat": "Câu trả lời đã lưu",
        "summary": "Tóm tắt nguồn",
        "faq": "Câu hỏi thường gặp",
        "outline": "Mục lục chủ đề",
        "timeline": "Dòng thời gian",
        "study_guide": "Hướng dẫn học",
        "briefing": "Bản tóm lược",
        "quiz": "Bài kiểm tra",
        "mindmap": "Sơ đồ tư duy",
        "flashcards": "Thẻ ghi nhớ",
        "audio": "Tóm tắt âm thanh",
        "report": "Báo cáo",
        "presentation": "Bản trình bày",
    },
    "en": {
        "manual": "Note",
        "chat": "Saved answer",
        "summary": "Source summary",
        "faq": "FAQ",
        "outline": "Topic outline",
        "timeline": "Timeline",
        "study_guide": "Study guide",
        "briefing": "Briefing",
        "quiz": "Quiz",
        "mindmap": "Mind map",
        "flashcards": "Flashcards",
        "audio": "Audio overview",
        "report": "Report",
        "presentation": "Presentation",
    },
    "fr": {
        "manual": "Note",
        "chat": "Réponse enregistrée",
        "summary": "Résumé des sources",
        "faq": "FAQ",
        "outline": "Plan thématique",
        "timeline": "Chronologie",
        "study_guide": "Guide d'étude",
        "briefing": "Note de synthèse",
        "quiz": "Quiz",
        "mindmap": "Carte mentale",
        "flashcards": "Fiches de révision",
        "audio": "Résumé audio",
        "report": "Rapport",
        "presentation": "Présentation",
    },
    "zh": {
        "manual": "笔记",
        "chat": "已保存的回答",
        "summary": "来源摘要",
        "faq": "常见问题",
        "outline": "主题大纲",
        "timeline": "时间线",
        "study_guide": "学习指南",
        "briefing": "简报",
        "quiz": "测验",
        "mindmap": "思维导图",
        "flashcards": "抽认卡",
        "audio": "音频概览",
        "report": "报告",
        "presentation": "演示文稿",
    },
    "es": {
        "manual": "Nota",
        "chat": "Respuesta guardada",
        "summary": "Resumen de las fuentes",
        "faq": "Preguntas frecuentes",
        "outline": "Índice temático",
        "timeline": "Cronología",
        "study_guide": "Guía de estudio",
        "briefing": "Informe breve",
        "quiz": "Cuestionario",
        "mindmap": "Mapa mental",
        "flashcards": "Tarjetas de estudio",
        "audio": "Resumen en audio",
        "report": "Informe",
        "presentation": "Presentación",
    },
    "de": {
        "manual": "Notiz",
        "chat": "Gespeicherte Antwort",
        "summary": "Quellenzusammenfassung",
        "faq": "Häufige Fragen",
        "outline": "Themenübersicht",
        "timeline": "Zeitleiste",
        "study_guide": "Lernhilfe",
        "briefing": "Kurzbericht",
        "quiz": "Quiz",
        "mindmap": "Mindmap",
        "flashcards": "Lernkarten",
        "audio": "Audio-Zusammenfassung",
        "report": "Bericht",
        "presentation": "Präsentation",
    },
}

# Chữ khung của file xuất theo ngôn ngữ.
CHROME: dict[str, dict[str, str]] = {
    "vi": {"updated": "Cập nhật: {when} (UTC)", "sources": "Nguồn trích dẫn", "page": ", tr. {page}",
           "footer": "_Xuất từ ResearchBook._"},
    "en": {"updated": "Updated: {when} (UTC)", "sources": "Cited sources", "page": ", p. {page}",
           "footer": "_Exported from ResearchBook._"},
    "fr": {"updated": "Mis à jour : {when} (UTC)", "sources": "Sources citées", "page": ", p. {page}",
           "footer": "_Exporté depuis ResearchBook._"},
    "zh": {"updated": "更新于：{when}（UTC）", "sources": "引用来源", "page": "，第 {page} 页",
           "footer": "_导出自 ResearchBook。_"},
    "es": {"updated": "Actualizado: {when} (UTC)", "sources": "Fuentes citadas", "page": ", p. {page}",
           "footer": "_Exportado desde ResearchBook._"},
    "de": {"updated": "Aktualisiert: {when} (UTC)", "sources": "Zitierte Quellen", "page": ", S. {page}",
           "footer": "_Exportiert aus ResearchBook._"},
}
# Nhiều trang của cùng một nguồn (trang "Nguồn trích dẫn" của bản trình bày): ", tr. 3, 5, 12".
PAGES: dict[str, tuple[str, str]] = {
    "vi": (", tr. {pages}", ", "), "en": (", p. {pages}", ", "), "fr": (", p. {pages}", ", "),
    "zh": ("，第 {pages} 页", "、"), "es": (", p. {pages}", ", "), "de": (", S. {pages}", ", "),
}
# Mã ngôn ngữ đặt vào tệp Word / PowerPoint (kiểm tra chính tả, chọn phông chữ Hán).
LOCALES = {"vi": "vi-VN", "en": "en-US", "fr": "fr-FR", "zh": "zh-CN", "es": "es-ES", "de": "de-DE"}
# Ghi chú Studio mà dòng "# ..." đầu bài là tiêu đề thật của tài liệu (bản .txt / .docx lấy làm tiêu đề).
TITLED_KINDS = ("report", "presentation")

# [n] trích dẫn còn lại trong bài nhưng nguồn đã bị xoá -> bỏ khỏi bản xuất.
_CITE = re.compile(r"\[(\s*\d{1,3}(?:\s*(?:[,;]|[-–])\s*\d{1,3})*\s*)\](?!\()")

_CITE_SPACED = re.compile(r"([ \t]*)" + _CITE.pattern)

def _drop_dangling(content: str, valid: set[int]) -> str:
    def repl(m: re.Match) -> str:
        nums = [int(x) for x in re.findall(r"\d{1,3}", m.group(2))]
        keep = [n for n in nums if n in valid]
        # Bỏ hết thì bỏ luôn khoảng trắng trước cụm: "ý [3]." -> "ý." (không còn "ý .").
        return m.group(1) + "".join(f"[{n}]" for n in keep) if keep else ""
    return _CITE_SPACED.sub(repl, content)

def export_lang(note: dict, setting: str | None = None) -> str:
    """Ngôn ngữ khung file xuất: ngôn ngữ Studio đã viết (meta "lang") -> ngôn ngữ đoán từ nội dung ghi chú ->
    "Ngôn ngữ trả lời" cố định của notebook (`setting`) -> tiếng Việt."""
    meta = note.get("meta") or {}
    lang = meta.get("lang") if isinstance(meta, dict) else None
    if lang in LANGS:
        return lang
    lang = detect(f"{note.get('title') or ''}\n{(note.get('content') or '')[:4000]}")
    if lang in LANGS:
        return lang
    return setting if setting in LANGS else "vi"

def note_to_markdown(note: dict, notebook_title: str | None = None, lang: str | None = None) -> str:
    """lang: vi / en / fr / zh / es / de cho phần khung; None -> export_lang(note)."""
    lang = lang if lang in LANGS else export_lang(note)
    words, kinds = CHROME[lang], KIND_LABELS[lang]
    citations: Sequence[dict] = note.get("citations") or []
    valid = {int(c["n"]) for c in citations if isinstance(c.get("n"), int)}
    body = _drop_dangling(note["content"], valid).rstrip()

    lines = [f"# {note['title']}", ""]
    meta = [kinds.get(note.get("kind", ""), kinds["manual"])]
    if notebook_title:
        meta.append(f"Notebook: {notebook_title}")
    meta.append(words["updated"].format(when=note["updated_at"][:16].replace("T", " ")))
    lines += [f"_{' · '.join(meta)}_", "", body, ""]

    if citations:
        lines += ["---", "", f"## {words['sources']}", ""]
        for c in sorted(citations, key=lambda c: c["n"]):
            page = words["page"].format(page=c["page_label"]) if c.get("page_label") else ""
            quote = " ".join(str(c.get("quote", "")).split())
            if len(quote) > 200:
                quote = cut_text(quote, 200) + "…"
            lines.append(f"[{c['n']}] **{c.get('source_title', '?')}**{page} — “{quote}”")
            lines.append("")
    lines.append(words["footer"])
    return "\n".join(lines).rstrip() + "\n"

@dataclass
class ExportDoc:
    """Phần chung của bản xuất .txt / .docx: tiêu đề, dòng thông tin, thân bài (Markdown, đã bỏ [n] mồ côi),
    danh sách nguồn trích dẫn và chữ khung theo ngôn ngữ của ghi chú."""
    lang: str
    title: str
    meta: str
    body: str
    sources_label: str
    sources: list[tuple[int, str, str, str]]     # (n, tên nguồn, ", tr. 3", đoạn trích)
    footer: str


def export_doc(note: dict, notebook_title: str | None = None, lang: str | None = None) -> ExportDoc:
    lang = lang if lang in LANGS else export_lang(note)
    words, kinds = CHROME[lang], KIND_LABELS[lang]
    citations: Sequence[dict] = note.get("citations") or []
    valid = {int(c["n"]) for c in citations if isinstance(c.get("n"), int)}
    body = _drop_dangling(note.get("content") or "", valid).strip()
    title = None
    if note.get("kind") in TITLED_KINDS:
        title, body = strip_title(body)
    meta = [kinds.get(note.get("kind", ""), kinds["manual"])]
    if notebook_title:
        meta.append(f"Notebook: {notebook_title}")
    meta.append(words["updated"].format(when=(note.get("updated_at") or "")[:16].replace("T", " ")))
    sources = []
    for c in sorted((c for c in citations if isinstance(c.get("n"), int)), key=lambda c: c["n"]):
        page = words["page"].format(page=c["page_label"]) if c.get("page_label") else ""
        quote = " ".join(str(c.get("quote", "")).split())
        if len(quote) > 200:
            quote = cut_text(quote, 200) + "…"
        sources.append((c["n"], str(c.get("source_title") or "?"), page, quote))
    return ExportDoc(lang=lang, title=title or note.get("title") or "", meta=" · ".join(meta), body=body,
                     sources_label=words["sources"], sources=sources, footer=words["footer"].strip("_"))


# ------------------------------------------------------------------ văn bản thuần (.txt)

_BULLETS = ("•", "◦", "▪")


def _underline(text: str, ch: str) -> str:
    return ch * max(3, min(display_width(text), 80))


def _text_table(rows: list[list[str]]) -> list[str]:
    cells = [[plain(c) for c in r] for r in rows]
    widths = [max(display_width(r[i]) for r in cells) for i in range(len(cells[0]))]

    def line(r: list[str]) -> str:
        return " | ".join(c + " " * (w - display_width(c)) for c, w in zip(r, widths)).rstrip()

    out = [line(cells[0]), "-+-".join("-" * w for w in widths)]
    return out + [line(r) for r in cells[1:]]


def markdown_to_text(md: str) -> str:
    """Markdown -> chữ thuần dễ đọc: tiêu đề gạch chân, gạch đầu dòng "•", bảng căn cột, bỏ **, *, `, link."""
    blocks = parse_blocks(md)
    top = min((b.level for b in blocks if b.kind == "heading"), default=1)
    out: list[str] = []

    def gap() -> None:
        if out and out[-1] != "":
            out.append("")

    for i, b in enumerate(blocks):
        listed = b.kind in ("bullet", "number")
        if not listed or (i and blocks[i - 1].kind not in ("bullet", "number")):
            gap()
        if b.kind == "heading":
            text = plain(b.text)
            out.append(text)
            if b.level == top:
                out.append(_underline(text, "-"))
        elif b.kind == "para":
            out += [plain(x) for x in b.text.split("\n")]
        elif b.kind == "bullet":
            out.append("  " * b.level + _BULLETS[min(b.level, 2)] + " " + plain(b.text))
        elif b.kind == "number":
            out.append("  " * b.level + b.marker + " " + plain(b.text))
        elif b.kind == "table":
            out += _text_table(b.rows)
        elif b.kind == "quote":
            out += ["  │ " + plain(x) for x in b.text.split("\n")]
        elif b.kind == "code":
            out += ["    " + x for x in b.text.split("\n")]
        elif b.kind == "hr":
            out.append("—" * 20)
    return "\n".join(out).strip("\n")


def note_to_text(note: dict, notebook_title: str | None = None, lang: str | None = None) -> str:
    """Ghi chú -> tệp .txt: tiêu đề, dòng thông tin, nội dung (giữ [n]), danh sách nguồn trích dẫn, dòng cuối."""
    doc = export_doc(note, notebook_title, lang)
    lines = [doc.title, _underline(doc.title, "="), "", doc.meta, ""]
    if doc.body:
        lines += [markdown_to_text(doc.body), ""]
    if doc.sources:
        lines += ["", doc.sources_label, _underline(doc.sources_label, "-"), ""]
        for n, src, page, quote in doc.sources:
            lines.append(f"[{n}] {src}{page} — “{quote}”" if quote else f"[{n}] {src}{page}")
        lines.append("")
    lines.append(doc.footer)
    return "\n".join(lines).rstrip() + "\n"


def safe_filename(title: str, ext: str = ".md") -> str:
    """Tên file từ tiêu đề: giữ tiếng Việt, bỏ ký tự Windows cấm."""
    name = unicodedata.normalize("NFC", title)
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", name)
    name = " ".join(name.split()).strip(" .")[:80] or "ghi-chu"
    return name + ext

def ascii_filename(title: str, ext: str = ".md") -> str:
    """Tên file chỉ ASCII cho header Content-Disposition (trình duyệt cũ)."""
    base = unicodedata.normalize("NFKD", title.replace("đ", "d").replace("Đ", "D"))
    base = "".join(ch for ch in base if not unicodedata.combining(ch))
    base = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-.")[:80] or "ghi-chu"
    return base + ext
