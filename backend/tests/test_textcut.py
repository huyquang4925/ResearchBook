import pytest

from app.chat.followups import parse_questions
from app.routers.notes import title_from_text
from app.routers.sources import _auto_title
from app.services.autotitle import _clean_generated_title
from app.services.textcut import cut_text
from app.studio.export import export_doc, note_to_markdown
from app.studio.pptx_export import _fit_title

JOINED = {
    "zh": "第一章 " + "研究方法与数据来源说明" * 40,
    "ja": "第1章 " + "研究の方法とデータについて" * 40,
    "th": "บทที่1 " + "วิธีการวิจัยและแหล่งข้อมูล" * 40,
}
SPACED = {
    "vi": "Phương pháp nghiên cứu và nguồn dữ liệu " * 20,
    "en": "Research methods and data sources " * 20,
    "de": "Geschwindigkeitsbegrenzung und Forschungsmethoden der Datenquellen " * 20,
}


def _note(text):
    return {"title": "Ghi chú", "kind": "manual", "content": "Ý chính [1].", "updated_at": "2026-12-25T10:00:00",
            "citations": [{"n": 1, "source_title": "Nguồn", "quote": text}]}


def _markdown_quote(text):
    return note_to_markdown(_note(text), lang="vi").split("“", 1)[1].split("”", 1)[0]


CUTS = {
    "note title": (title_from_text, 80),
    "source title": (_auto_title, 80),
    "generated title": (_clean_generated_title, 90),
    "follow-up question": (lambda text: parse_questions(f"- {text}")[0], 200),
    "markdown export": (_markdown_quote, 200),
    "document export": (lambda text: export_doc(_note(text), lang="vi").sources[0][3], 200),
}


@pytest.mark.parametrize("place", CUTS)
@pytest.mark.parametrize("lang", JOINED)
def test_text_without_spaces_keeps_its_length(place, lang):
    cut, limit = CUTS[place]
    result = cut(JOINED[lang]).rstrip("…")
    assert result == JOINED[lang][:limit]


@pytest.mark.parametrize("place", CUTS)
@pytest.mark.parametrize("lang", SPACED)
def test_text_with_spaces_is_still_cut_between_words(place, lang):
    cut, limit = CUTS[place]
    assert cut(SPACED[lang]).rstrip("…") == SPACED[lang][:limit].rsplit(" ", 1)[0]


@pytest.mark.parametrize("lang", JOINED)
def test_slide_title_without_spaces_fills_the_slide(lang):
    title, _ = _fit_title(JOINED[lang], (32, 28, 24), 12, 1.2, 2)
    assert title.endswith("…") and len(title) > 30
    assert JOINED[lang].startswith(title.rstrip("…"))


def test_a_space_in_the_first_half_is_not_used():
    assert cut_text("ab " + "c" * 20, 10) == "ab ccccccc"
    assert cut_text("abcdef ghijkl", 10) == "abcdef"
    assert cut_text("a" * 20, 10) == "a" * 10
