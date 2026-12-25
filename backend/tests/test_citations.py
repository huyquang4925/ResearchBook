"""Trích dẫn bấm được: số trang gốc của PDF, và trích dẫn trỏ tới đoạn không còn tồn tại."""

from __future__ import annotations

import io
import json

import pytest
from conftest import FIXTURES, wait_for_source
from test_chat import FakeProvider, chat  # noqa: F401

from app.chat.citation_check import label_for, page_range_label, refresh_citations
from app.chat.citations import QUOTE_CHARS, make_quote
from app.db import connect
from app.ingest.pdf import extract_pdf
from app.main import app
from app.providers.base import StreamEvent, Usage
from app.providers.registry import ModelRegistry, get_registry


def labeled_pdf() -> bytes:
    """PDF mẫu 3 trang, đánh số gốc: trang 1 = "iv", trang 2-3 = "12", "13"."""
    import pypdf

    w = pypdf.PdfWriter(clone_from=str(FIXTURES / "sample.pdf"))
    w.set_page_label(0, 0, style="/r", start=4)
    w.set_page_label(1, 2, style="/D", start=12)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


# ------------------------------------------------------------------ nhãn trang


def test_label_helpers():
    labels = ["iv", "12", "13"]
    assert label_for(1, labels) == "iv" and label_for(3, labels) == "13"
    assert label_for(5, labels) == "5"         # ngoài bảng -> số thứ tự
    assert label_for(2, None) == "2" and label_for(None, labels) is None
    assert page_range_label(2, 3, labels) == "12–13"
    assert page_range_label(2, 2, labels) == "12"
    assert page_range_label(1, 3, None) == "1–3"


def test_extract_pdf_page_labels():
    assert extract_pdf(FIXTURES / "sample.pdf").page_labels is None  # 1,2,3 -> không cần lưu
    assert extract_pdf(labeled_pdf()).page_labels == ["iv", "12", "13"]


@pytest.fixture()
def fake(client, tmp_path):
    models = tmp_path / "models.json"
    models.write_text(json.dumps({"models": [{"provider": "fake", "model": "f", "label": "F"}]}), encoding="utf-8")
    provider = FakeProvider()
    app.dependency_overrides[get_registry] = lambda: ModelRegistry({"fake": provider}, models)
    yield provider
    app.dependency_overrides.pop(get_registry, None)


@pytest.fixture()
def nb(client):
    nid = client.post("/api/notebooks", json={"title": "Trích dẫn"}).json()["id"]
    yield nid
    client.delete(f"/api/notebooks/{nid}")


def upload_labeled(client, nid) -> str:
    r = client.post(f"/api/notebooks/{nid}/sources/upload",
                    files=[("files", ("sach.pdf", labeled_pdf(), "application/pdf"))])
    sid = r.json()["created"][0]["id"]
    assert wait_for_source(client, sid)["status"] == "ready"
    return sid


def test_original_page_numbers_everywhere(client, fake, nb):
    sid = upload_labeled(client, nb)

    content = client.get(f"/api/sources/{sid}/content").json()
    assert [(p["page"], p["label"]) for p in content["pages"]] == [(1, "iv"), (2, "12"), (3, "13")]
    assert content["pages"][1]["offset"] > 0
    assert content["chunks"][0]["page_label"] == "iv–13"  # 1 đoạn trải cả 3 trang

    chunk = client.get(f"/api/chunks/{content['chunks'][0]['id']}").json()
    assert chunk["page_label"] == "iv–13"

    fake.script = [StreamEvent.token("Bạch Đằng [1]."), StreamEvent.make_usage(Usage(1, 1))]
    _, events = chat(client, nb, question="Bạch Đằng?")
    # Prompt gửi AI cũng ghi số trang gốc.
    assert 'page="iv-13"' in fake.calls[-1]["messages"][-1].text
    assert dict(events)["citations"]["citations"][0]["page_label"] == "iv–13"
    assert client.get(f"/api/notebooks/{nb}/messages").json()[-1]["citations"][0]["page_label"] == "iv–13"


def test_dangling_citations_are_dropped_not_errors(client, fake, nb):
    sid = upload_labeled(client, nb)
    keep = client.post(f"/api/notebooks/{nb}/sources/text",
                       json={"text": "Hà Nội là thủ đô ngàn năm văn hiến của Việt Nam."}).json()["id"]
    wait_for_source(client, keep)
    fake.script = [StreamEvent.token("A [1]. B [2]."), StreamEvent.make_usage(Usage(1, 1))]
    _, events = chat(client, nb, question="Tóm tắt")
    mid = events[0][1]["message_id"]
    assert len(dict(events)["citations"]["citations"]) == 2
    note = client.post(f"/api/messages/{mid}/save-as-note").json()
    assert len(note["citations"]) == 2

    # Xoá một nguồn: trích dẫn của nó biến mất (không lỗi), trích dẫn còn lại giữ nguyên.
    client.delete(f"/api/sources/{sid}")
    msg = client.get(f"/api/notebooks/{nb}/messages").json()[-1]
    assert [c["source_id"] for c in msg["citations"]] == [keep]
    assert [c["source_id"] for c in client.get(f"/api/notes/{note['id']}").json()["citations"]] == [keep]

    # Dữ liệu trích dẫn hỏng trong DB cũng không làm lỗi API.
    conn = connect()
    try:
        with conn:
            conn.execute("UPDATE messages SET citations = ? WHERE id = ?",
                         (json.dumps([{"n": 1, "chunk_id": 999999, "source_id": "khong-co"}, {"bogus": True}, 5]), mid))
    finally:
        conn.close()
    assert client.get(f"/api/notebooks/{nb}/messages").json()[-1]["citations"] == []


def test_stale_chunk_id_is_relocated_by_quote(client, fake, nb):
    """Đoạn cũ không còn (nguồn đã xử lý lại, id đổi): tìm lại đúng đoạn theo trích đoạn.
    id bị SQLite dùng lại cho nguồn KHÁC thì không được trỏ nhầm sang nguồn đó."""
    text = "Ngô Quyền đánh tan quân Nam Hán trên sông Bạch Đằng năm 938, chấm dứt Bắc thuộc."
    sid = client.post(f"/api/notebooks/{nb}/sources/text", json={"text": text}).json()["id"]
    wait_for_source(client, sid)
    other = client.post(f"/api/notebooks/{nb}/sources/text", json={"text": "Một nguồn hoàn toàn khác về Huế."}).json()["id"]
    wait_for_source(client, other)
    fake.script = [StreamEvent.token("Năm 938 [1]."), StreamEvent.make_usage(Usage(1, 1))]
    _, events = chat(client, nb, question="Năm nào?")
    mid = events[0][1]["message_id"]
    real = client.get(f"/api/sources/{sid}/content").json()["chunks"][0]
    other_chunk = client.get(f"/api/sources/{other}/content").json()["chunks"][0]

    conn = connect()
    try:
        cites = json.loads(conn.execute("SELECT citations FROM messages WHERE id = ?", (mid,)).fetchone()[0])
        for bad_id in (999999, other_chunk["id"]):  # id không tồn tại / id của nguồn khác
            cites[0]["chunk_id"], cites[0]["char_start"] = bad_id, 12345
            with conn:
                conn.execute("UPDATE messages SET citations = ? WHERE id = ?", (json.dumps(cites), mid))
            c = client.get(f"/api/notebooks/{nb}/messages").json()[-1]["citations"][0]
            assert c["source_id"] == sid and c["chunk_id"] == real["id"]
            assert c["char_start"] == real["char_start"]

        # Nguồn Word xử lý lại sinh thêm dấu định dạng (**đậm**, *nghiêng*) -> trích đoạn cũ
        # (chữ trơn) vẫn tìm lại được đúng chỗ.
        with conn:
            conn.execute("UPDATE source_contents SET text = ? WHERE source_id = ?",
                         ("**Ngô Quyền** đánh tan *quân Nam Hán* trên sông <u>Bạch Đằng</u> năm 938.", sid))
        cites[0]["chunk_id"] = 999999
        with conn:
            conn.execute("UPDATE messages SET citations = ? WHERE id = ?", (json.dumps(cites), mid))
        c = client.get(f"/api/notebooks/{nb}/messages").json()[-1]["citations"][0]
        assert c["source_id"] == sid and c["chunk_id"] == real["id"]

        # Trích đoạn không còn trong nguồn -> bỏ chip.
        cites[0]["chunk_id"], cites[0]["quote"] = 999999, "đoạn văn này không hề tồn tại trong nguồn nào cả"
        with conn:
            conn.execute("UPDATE messages SET citations = ? WHERE id = ?", (json.dumps(cites), mid))
    finally:
        conn.close()
    assert client.get(f"/api/notebooks/{nb}/messages").json()[-1]["citations"] == []


def test_refresh_citations_passthrough():
    conn = connect()
    try:
        assert refresh_citations(conn, None) is None
        assert refresh_citations(conn, []) == []
    finally:
        conn.close()


def test_make_quote_keeps_text_written_without_spaces():
    """Chữ viết liền (Trung, Nhật, Thái) chỉ có khoảng trắng ở đầu: không cắt về tận chỗ đó."""
    for text in ("第一章 " + "研究方法与数据来源说明" * 40, "第1章 " + "研究の方法とデータについて" * 40,
                 "บทที่1 " + "วิธีการวิจัยและแหล่งข้อมูล" * 40):
        assert make_quote(text) == text[:QUOTE_CHARS] + "…"


def test_make_quote_still_cuts_between_words():
    for text in ("Phương pháp nghiên cứu và nguồn dữ liệu " * 20, "Research methods and data sources " * 20):
        text = text.strip()
        quote = make_quote(text)
        assert quote == text[:QUOTE_CHARS].rsplit(" ", 1)[0] + "…"
        assert text[len(quote) - 1] == " "  # không cắt giữa từ
    assert make_quote("Câu  ngắn\nhai dòng.") == "Câu ngắn hai dòng."
