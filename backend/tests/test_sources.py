"""Test tải lên và xử lý nguồn: PDF (có số trang), DOCX, TXT/MD, dán văn bản, URL."""

from __future__ import annotations

import io
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from conftest import FIXTURES, wait_for_source

from app.config import settings
from app.db import connect
from app.ingest import url as url_mod
from app.services.vi_text import to_search_text


def upload(client, notebook_id, *files):
    """files: (tên file, bytes, content-type)"""
    return client.post(
        f"/api/notebooks/{notebook_id}/sources/upload",
        files=[("files", f) for f in files],
    )


def fts_hits(notebook_id: str, query: str) -> list[tuple[int, int | None]]:
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT c.position, c.page FROM chunks_fts f JOIN chunks c ON c.id = f.rowid"
            " WHERE chunks_fts MATCH ? AND c.notebook_id = ? ORDER BY c.position",
            (to_search_text(query), notebook_id),
        ).fetchall()
        return [(r["position"], r["page"]) for r in rows]
    finally:
        conn.close()


# ------------------------------------------------------------------ PDF


def test_pdf_upload_keeps_page_numbers(client, notebook):
    pdf = (FIXTURES / "sample.pdf").read_bytes()
    r = upload(client, notebook["id"], ("Lịch_sử mẫu.pdf", pdf, "application/pdf"))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["rejected"] == []
    created = body["created"][0]
    # Trả về ngay, chưa xử lý xong (không chặn request).
    assert created["status"] in ("processing", "ready")
    assert created["type"] == "pdf"
    assert created["title"] == "Lịch sử mẫu"
    assert created["original_name"] == "Lịch_sử mẫu.pdf"

    src = wait_for_source(client, created["id"])
    assert src["status"] == "ready", src["error"]
    assert src["page_count"] == 3
    assert src["chunk_count"] >= 1
    assert src["char_count"] > 300

    content = client.get(f"/api/sources/{created['id']}/content").json()
    text = content["text"]
    assert "Khởi nghĩa Hai Bà Trưng" in text
    assert "Chiếu dời đô" in text
    pages = {c["page"] for c in content["chunks"]} | {c["page_end"] for c in content["chunks"]}
    assert pages <= {1, 2, 3}

    # Mỗi chunk là lát cắt liên tục của văn bản gốc -> tô sáng được khi trích dẫn.
    for c in content["chunks"]:
        detail = client.get(f"/api/chunks/{c['id']}").json()
        assert detail["content"] == text[c["char_start"]:c["char_end"]]

    # Tìm từ khoá riêng của từng trang (không dấu, chữ đ) -> đúng số trang.
    for keyword, page in (("TRONGDONG", 1), ("cocngam", 2), ("CHIẾUDỜIĐÔ", 3)):
        hits = fts_hits(notebook["id"], keyword)
        assert hits, keyword
        conn = connect()
        try:
            row = conn.execute(
                "SELECT c.page, c.page_end FROM chunks_fts f JOIN chunks c ON c.id = f.rowid"
                " WHERE chunks_fts MATCH ? AND c.notebook_id = ?",
                (to_search_text(keyword), notebook["id"]),
            ).fetchone()
        finally:
            conn.close()
        assert row["page"] <= page <= row["page_end"], (keyword, dict(row))


def test_pdf_small_chunks_map_to_correct_pages():
    """Chia nhỏ để mỗi trang thành chunk riêng: số trang phải khớp từng chunk."""
    from app.ingest.pdf import extract_pdf
    from app.services.chunker import chunk_text

    doc = extract_pdf(FIXTURES / "sample.pdf")
    assert doc.page_count == 3
    assert [p for _, p in doc.page_map] == [1, 2, 3]
    chunks = chunk_text(doc.text, doc.page_map, target_tokens=40, max_tokens=60, overlap_tokens=15)
    assert len(chunks) >= 3
    seen = set()
    for c in chunks:
        assert doc.text[c.char_start:c.char_end] == c.content
        assert 1 <= c.page <= c.page_end <= 3
        # Từ khoá của trang N phải nằm trong chunk có khoảng trang chứa N.
        for keyword, page in (("TRỐNGĐỒNG", 1), ("CỌCNGẦM", 2), ("CHIẾUDỜIĐÔ", 3)):
            if keyword in c.content:
                assert c.page <= page <= c.page_end, (keyword, c)
                seen.add(keyword)
    assert seen == {"TRỐNGĐỒNG", "CỌCNGẦM", "CHIẾUDỜIĐÔ"}
    # Chunk đầu tiên chỉ ở trang 1, chunk cuối chỉ ở trang 3.
    assert (chunks[0].page, chunks[0].page_end) == (1, 1)
    assert (chunks[-1].page, chunks[-1].page_end) == (3, 3)
    # Các chunk liền nhau có chồng lấn hoặc nối tiếp, không bỏ sót nội dung.
    for a, b in zip(chunks, chunks[1:]):
        assert b.char_start <= a.char_end + 2


def test_scanned_pdf_reports_vietnamese_error(client, notebook):
    pdf = (FIXTURES / "scanned.pdf").read_bytes()
    created = upload(client, notebook["id"], ("scan.pdf", pdf, "application/pdf")).json()["created"][0]
    src = wait_for_source(client, created["id"])
    assert src["status"] == "error"
    # Chưa có model đọc ảnh (test không có API key) -> báo rõ và hướng dẫn điền key.
    assert "không có lớp chữ" in src["error"] and "API key" in src["error"] and "_API_KEY" not in src["error"]
    assert client.get(f"/api/sources/{created['id']}/content").status_code == 409


def test_encrypted_pdf_reports_password_error(client, notebook):
    pdf = (FIXTURES / "encrypted.pdf").read_bytes()
    created = upload(client, notebook["id"], ("khoa.pdf", pdf, "application/pdf")).json()["created"][0]
    src = wait_for_source(client, created["id"])
    assert src["status"] == "error"
    assert "mật khẩu" in src["error"]


def test_fake_pdf_is_rejected(client, notebook):
    r = upload(client, notebook["id"], ("anh.pdf", b"\x89PNG\r\n\x1a\nxxxx", "application/pdf"))
    assert r.status_code == 400
    assert "không phải PDF" in r.json()["detail"]


# ------------------------------------------------------------------ giới hạn & định dạng


def test_file_too_large_is_rejected(client, notebook):
    big = b"%PDF-1.4\n" + b"0" * (settings.max_upload_bytes + 10)
    r = upload(client, notebook["id"], ("lon.pdf", big, "application/pdf"))
    assert r.status_code == 413
    assert "vượt quá dung lượng" in r.json()["detail"]
    assert "1 MB" in r.json()["detail"]
    # Không để lại file rác trên ổ đĩa.
    folder = settings.uploads_dir / notebook["id"]
    assert not folder.exists() or not any(folder.iterdir())


def test_unsupported_and_mixed_uploads(client, notebook):
    r = upload(client, notebook["id"], ("cu.doc", b"abc", "application/msword"))
    assert r.status_code == 400
    assert ".docx" in r.json()["detail"]

    r = upload(client, notebook["id"], ("anh.gif", b"GIF89a", "image/gif"))
    assert r.status_code == 400
    assert "không được hỗ trợ" in r.json()["detail"] and "PNG" in r.json()["detail"]

    # Ảnh được hỗ trợ (đọc chữ bằng AI) nhưng nội dung phải đúng là ảnh.
    r = upload(client, notebook["id"], ("anh.png", b"abc", "image/png"))
    assert r.status_code == 400
    assert "không phải ảnh" in r.json()["detail"]

    # Một file hợp lệ + một file lỗi: file hợp lệ vẫn được tạo.
    r = upload(
        client,
        notebook["id"],
        ("ghi-chu.txt", "Ghi chú về Hà Nội".encode(), "text/plain"),
        ("rong.txt", b"", "text/plain"),
    )
    assert r.status_code == 201
    body = r.json()
    assert len(body["created"]) == 1
    assert body["rejected"] == [{"filename": "rong.txt", "error": "File rỗng (0 byte)."}]


def test_too_many_files(client, notebook):
    files = [(f"f{i}.txt", b"noi dung", "text/plain") for i in range(settings.max_files_per_upload + 1)]
    r = upload(client, notebook["id"], *files)
    assert r.status_code == 400
    assert "tối đa" in r.json()["detail"]


def test_upload_to_missing_notebook(client):
    r = upload(client, "khong-ton-tai", ("a.txt", b"abc", "text/plain"))
    assert r.status_code == 404


def test_filename_path_is_sanitized(client, notebook):
    r = upload(client, notebook["id"], ("..\\..\\evil.txt", "Nội dung".encode(), "text/plain"))
    assert r.status_code == 201
    src = r.json()["created"][0]
    assert src["original_name"] == "evil.txt"


# ------------------------------------------------------------------ DOCX / TXT / MD


def make_docx() -> bytes:
    from docx import Document

    d = Document()
    d.core_properties.title = "Báo cáo thử nghiệm"
    d.add_heading("Giới thiệu", level=1)
    d.add_paragraph("Đây là đoạn mở đầu nói về phở bò Nam Định.")
    d.add_paragraph("Mục thứ nhất", style="List Bullet")
    table = d.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Món", "Giá"
    table.cell(1, 0).text, table.cell(1, 1).text = "Bún chả", "50.000đ"
    d.add_heading("Kết luận", level=2)
    d.add_paragraph("Ẩm thực Việt Nam rất phong phú.")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_docx_upload(client, notebook):
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    created = upload(client, notebook["id"], ("bao-cao.docx", make_docx(), mime)).json()["created"][0]
    src = wait_for_source(client, created["id"])
    assert src["status"] == "ready", src["error"]
    text = client.get(f"/api/sources/{created['id']}/content").json()["text"]
    assert "# Giới thiệu" in text
    assert "## Kết luận" in text
    assert "- Mục thứ nhất" in text
    assert "| Bún chả | 50.000đ |" in text
    assert fts_hits(notebook["id"], "pho bo nam dinh")


def test_docx_keeps_inline_formatting(tmp_path):
    from docx import Document
    from docx.enum.text import WD_UNDERLINE

    from app.ingest.word import extract_docx

    d = Document()
    d.add_heading("Chương **một**", level=1)  # tiêu đề: không in đậm thêm
    p = d.add_paragraph("Bình thường ")
    p.add_run("đậm").bold = True
    p.add_run(" và ")
    p.add_run("nghiêng").italic = True
    p.add_run(" và ")
    r = p.add_run("gạch chân")
    r.underline = WD_UNDERLINE.SINGLE
    p.add_run(" và ")
    r = p.add_run("cả hai")
    r.bold = r.italic = True
    p.add_run(" và ")
    p.add_run("gạch ngang").font.strike = True
    # Word hay cắt một cụm chữ thành nhiều run cùng định dạng -> phải gộp lại.
    q = d.add_paragraph()
    q.add_run("Lời ").italic = True
    q.add_run("thoại").italic = True
    q.add_run(" kết thúc.")
    d.add_paragraph("Không ").add_run("đậm ").bold = False
    path = tmp_path / "f.docx"
    d.save(path)

    text = extract_docx(path).text
    assert "# Chương **một**" in text
    assert ("Bình thường **đậm** và *nghiêng* và <u>gạch chân</u> và ***cả hai*** và ~~gạch ngang~~"
            in text)
    assert "*Lời thoại* kết thúc." in text
    assert "Không đậm" in text and "**" not in text.split("Không")[1]


def test_corrupt_docx(client, notebook):
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    created = upload(client, notebook["id"], ("hong.docx", b"PK\x03\x04garbage", mime)).json()["created"][0]
    src = wait_for_source(client, created["id"])
    assert src["status"] == "error"
    assert "Word" in src["error"]


_TONE_MARKS = "̣̀́̃̉"  # huyền, sắc, ngã, hỏi, nặng


def encode_cp1258(text: str) -> bytes:
    """Mã hoá như Windows-1258 thật: chữ có dấu thanh = chữ gốc + dấu thanh rời."""
    import unicodedata

    out = bytearray()
    for ch in text:
        try:
            out += ch.encode("cp1258")
            continue
        except UnicodeEncodeError:
            pass
        parts = unicodedata.normalize("NFD", ch)
        tones = "".join(m for m in parts if m in _TONE_MARKS)
        base = unicodedata.normalize("NFC", "".join(m for m in parts if m not in _TONE_MARKS))
        out += (base + tones).encode("cp1258")
    return bytes(out)


KIEU = (
    "Truyện Kiều của Nguyễn Du.\n\n"
    "Trăm năm trong cõi người ta, chữ tài chữ mệnh khéo là ghét nhau. "
    "Trải qua một cuộc bể dâu, những điều trông thấy mà đau đớn lòng. "
    "Lạ gì bỉ sắc tư phong, trời xanh quen thói má hồng đánh ghen."
)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp1258"])
def test_txt_encodings(client, notebook, encoding):
    data = encode_cp1258(KIEU) if encoding == "cp1258" else KIEU.encode(encoding)
    created = upload(client, notebook["id"], ("kieu.txt", data, "text/plain")).json()["created"][0]
    src = wait_for_source(client, created["id"])
    assert src["status"] == "ready", src["error"]
    got = client.get(f"/api/sources/{created['id']}/content").json()["text"]
    # cp1258 lưu dấu thanh rời; sau chuẩn hoá NFC phải giống hệt văn bản gốc.
    assert got == KIEU


def test_markdown_headings(client, notebook):
    md = "# Chương một\n\nNội dung chương một.\n\n## Phần phụ\n\nChi tiết phần phụ về Đà Lạt."
    created = upload(client, notebook["id"], ("ghi-chu.md", md.encode(), "text/markdown")).json()["created"][0]
    src = wait_for_source(client, created["id"])
    assert src["status"] == "ready"
    assert src["type"] == "md"
    chunks = client.get(f"/api/sources/{created['id']}/content").json()["chunks"]
    assert chunks[0]["heading"] == "Chương một"
    assert fts_hits(notebook["id"], "da lat")


# ------------------------------------------------------------------ dán văn bản


def test_paste_text(client, notebook):
    r = client.post(
        f"/api/notebooks/{notebook['id']}/sources/text",
        json={"text": "Vịnh Hạ Long là di sản thiên nhiên thế giới.\nNằm ở Quảng Ninh."},
    )
    assert r.status_code == 201
    src = wait_for_source(client, r.json()["id"])
    assert src["status"] == "ready"
    assert src["title"] == "Vịnh Hạ Long là di sản thiên nhiên thế giới."
    assert fts_hits(notebook["id"], "vinh ha long")

    r = client.post(f"/api/notebooks/{notebook['id']}/sources/text", json={"text": "   "})
    assert r.status_code == 422
    assert "trống" in r.json()["detail"]


# ------------------------------------------------------------------ bật/tắt, xoá, xử lý lại


def test_toggle_rename_delete(client, notebook):
    nid = notebook["id"]
    ids = []
    for i in range(2):
        r = client.post(f"/api/notebooks/{nid}/sources/text", json={"text": f"Văn bản số {i}", "title": f"T{i}"})
        ids.append(r.json()["id"])
    for sid in ids:
        wait_for_source(client, sid)

    r = client.patch(f"/api/sources/{ids[0]}", json={"enabled": False, "title": "Đổi tên"})
    assert r.json()["enabled"] is False and r.json()["title"] == "Đổi tên"

    r = client.patch(f"/api/notebooks/{nid}/sources/enabled", json={"enabled": False})
    assert all(s["enabled"] is False for s in r.json())
    r = client.patch(f"/api/notebooks/{nid}/sources/enabled", json={"enabled": True, "source_ids": [ids[1]]})
    assert {s["id"]: s["enabled"] for s in r.json()} == {ids[0]: False, ids[1]: True}

    assert client.get(f"/api/notebooks/{nid}").json()["source_count"] == 2
    assert client.delete(f"/api/sources/{ids[0]}").status_code == 204
    assert client.get(f"/api/sources/{ids[0]}").status_code == 404
    assert [s["id"] for s in client.get(f"/api/notebooks/{nid}/sources").json()] == [ids[1]]


def test_delete_removes_file_and_chunks(client, notebook):
    pdf = (FIXTURES / "sample.pdf").read_bytes()
    created = upload(client, notebook["id"], ("a.pdf", pdf, "application/pdf")).json()["created"][0]
    wait_for_source(client, created["id"])
    files = list((settings.uploads_dir / notebook["id"]).iterdir())
    assert len(files) == 1
    assert client.delete(f"/api/sources/{created['id']}").status_code == 204
    assert not files[0].exists()
    assert fts_hits(notebook["id"], "TRONGDONG") == []


def test_delete_notebook_removes_upload_folder(client):
    nb = client.post("/api/notebooks", json={"title": "Xoá"}).json()
    pdf = (FIXTURES / "sample.pdf").read_bytes()
    created = upload(client, nb["id"], ("a.pdf", pdf, "application/pdf")).json()["created"][0]
    wait_for_source(client, created["id"])
    folder = settings.uploads_dir / nb["id"]
    assert folder.is_dir()
    client.delete(f"/api/notebooks/{nb['id']}")
    assert not folder.exists()


def test_reprocess(client, notebook):
    r = client.post(f"/api/notebooks/{notebook['id']}/sources/text", json={"text": "Huế mộng mơ."})
    sid = r.json()["id"]
    wait_for_source(client, sid)
    r = client.post(f"/api/sources/{sid}/reprocess")
    assert r.status_code == 200
    src = wait_for_source(client, sid)
    assert src["status"] == "ready"
    assert src["chunk_count"] == 1  # không bị nhân đôi chunk


# ------------------------------------------------------------------ URL


ARTICLE = """<!doctype html><html><head><meta charset="utf-8">
<title>Chiến dịch Điện Biên Phủ | Báo Mẫu</title></head><body>
<nav><a href="/">Trang chủ</a> <a href="/the-thao">Thể thao</a> <a href="/giai-tri">Giải trí</a></nav>
<div class="ads">QUẢNG CÁO: Mua ngay giảm giá 50% hôm nay!</div>
<article><h1>Chiến dịch Điện Biên Phủ</h1>
<p>Chiến dịch Điện Biên Phủ là trận đánh lớn nhất trong Chiến tranh Đông Dương lần thứ nhất,
diễn ra từ ngày 13 tháng 3 đến ngày 7 tháng 5 năm 1954 tại lòng chảo Mường Thanh.</p>
<h2>Bối cảnh</h2>
<p>Năm 1953, quân Pháp xây dựng tập đoàn cứ điểm mạnh nhất Đông Dương tại đây với mục tiêu
thu hút và tiêu diệt chủ lực đối phương. Kế hoạch Navarre đặt nhiều kỳ vọng vào cứ điểm này.</p>
</article>
<footer>© 2026 Báo Mẫu. Liên hệ quảng cáo: 0123 456 789.</footer></body></html>"""


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        routes = {
            "/bai-viet": (200, "text/html; charset=utf-8", ARTICLE.encode()),
            "/chuyen": (302, None, b""),
            "/khong-co": (404, "text/html", b"not found"),
            "/rong": (200, "text/html", b"<html><body><nav>Menu</nav></body></html>"),
            "/tai-lieu.pdf": (200, "application/pdf", (FIXTURES / "sample.pdf").read_bytes()),
            "/anh.png": (200, "image/png", b"\x89PNG...."),
        }
        code, ctype, body = routes.get(self.path, (404, "text/plain", b""))
        self.send_response(code)
        if code == 302:
            self.send_header("Location", "/bai-viet")
        if ctype:
            self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def web(monkeypatch):
    """Máy chủ web giả trên 127.0.0.1. Vì bình thường localhost bị chặn, test
    cho phân giải tên miền "bao-mau.test" sang một IP công cộng giả, và
    thay httpx transport để mọi kết nối thực sự đi tới máy chủ giả."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]

    import httpx

    real_client = url_mod.make_client

    def fake_resolve(host):
        if host == "bao-mau.test":
            return ["93.184.216.34"]
        return url_mod.socket.gethostbyname_ex(host)[2] if host != "localhost" else ["127.0.0.1"]

    class Redirect(httpx.HTTPTransport):
        def handle_request(self, request):
            request.url = request.url.copy_with(scheme="http", host="127.0.0.1", port=port)
            return super().handle_request(request)

    def fake_client():
        c = real_client()
        c._transport = Redirect()
        return c

    monkeypatch.setattr(url_mod, "resolve_host", fake_resolve)
    monkeypatch.setattr(url_mod, "make_client", fake_client)
    monkeypatch.setattr(url_mod, "_connected_ip", lambda resp: "93.184.216.34")
    yield "http://bao-mau.test"
    server.shutdown()


def add_url(client, nid, url):
    return client.post(f"/api/notebooks/{nid}/sources/url", json={"url": url})


def test_url_extracts_main_content(client, notebook, web):
    r = add_url(client, notebook["id"], f"{web}/bai-viet")
    assert r.status_code == 201
    src = wait_for_source(client, r.json()["id"])
    assert src["status"] == "ready", src["error"]
    assert src["title"] == "Chiến dịch Điện Biên Phủ"  # tiêu đề trang thay cho URL
    text = client.get(f"/api/sources/{src['id']}/content").json()["text"]
    assert "lòng chảo Mường Thanh" in text
    assert "Bối cảnh" in text
    # Bỏ menu, quảng cáo, chân trang.
    assert "QUẢNG CÁO" not in text
    assert "Giải trí" not in text
    assert "0123 456 789" not in text


def test_same_page_text_does_not_depend_on_earlier_pages():
    """Đoạn lặp ở nhiều trang (điều khoản, lời giới thiệu) không được mất dần theo số trang đã đọc."""
    texts = [url_mod.extract_html(ARTICLE).text for _ in range(5)]
    assert "Kế hoạch Navarre" in texts[0]
    assert texts == [texts[0]] * 5


def test_url_redirect_and_pdf(client, notebook, web):
    src = wait_for_source(client, add_url(client, notebook["id"], f"{web}/chuyen").json()["id"])
    assert src["status"] == "ready", src["error"]
    assert src["url"].endswith("/bai-viet")

    src = wait_for_source(client, add_url(client, notebook["id"], f"{web}/tai-lieu.pdf").json()["id"])
    assert src["status"] == "ready", src["error"]
    assert src["page_count"] == 3


@pytest.mark.parametrize(
    "path, expected",
    [
        ("/khong-co", "404"),
        ("/rong", "Không lấy được nội dung chính"),
        ("/anh.png", "Không hỗ trợ loại nội dung"),
    ],
)
def test_url_errors(client, notebook, web, path, expected):
    src = wait_for_source(client, add_url(client, notebook["id"], f"{web}{path}").json()["id"])
    assert src["status"] == "error"
    assert expected in src["error"]


def test_url_validation_and_localhost_block(client, notebook):
    r = add_url(client, notebook["id"], "ftp://example.com/a")
    assert r.status_code == 422 and "http" in r.json()["detail"]
    r = add_url(client, notebook["id"], "   ")
    assert r.status_code == 422

    for bad in ("http://localhost:8000/api/health", "http://127.0.0.1:8000/", "http://169.254.169.254/latest"):
        src = wait_for_source(client, add_url(client, notebook["id"], bad).json()["id"])
        assert src["status"] == "error", bad
        assert "nội bộ" in src["error"], (bad, src["error"])


def test_url_without_scheme_gets_https(client, notebook):
    r = add_url(client, notebook["id"], "vi.wikipedia.org/wiki/Hà_Nội")
    assert r.status_code == 201
    assert r.json()["url"] == "https://vi.wikipedia.org/wiki/Hà_Nội"
    # Không chờ xử lý (cần Internet); xoá luôn.
    client.delete(f"/api/sources/{r.json()['id']}")


# ------------------------------------------------------------------ xử lý nền


def test_processing_does_not_block_request(client, notebook, monkeypatch):
    """Request tạo nguồn trả về ngay với status 'processing' trong khi job còn chạy."""
    from app.services import ingestion

    gate = threading.Event()
    real_extract = ingestion.extract_file

    def slow_extract(path, source_type):
        assert gate.wait(10), "test không mở cổng"
        return real_extract(path, source_type)

    monkeypatch.setattr(ingestion, "extract_file", slow_extract)
    r = upload(client, notebook["id"], ("cham.txt", "Văn bản xử lý chậm".encode(), "text/plain"))
    assert r.status_code == 201
    sid = r.json()["created"][0]["id"]
    assert r.json()["created"][0]["status"] == "processing"
    assert client.get(f"/api/sources/{sid}").json()["status"] == "processing"
    # Trong lúc job đang chạy, xử lý lại bị từ chối (tránh chạy trùng).
    assert client.post(f"/api/sources/{sid}/reprocess").status_code == 409
    # Các API khác vẫn phản hồi bình thường.
    assert client.get(f"/api/notebooks/{notebook['id']}/sources").status_code == 200

    gate.set()
    assert wait_for_source(client, sid)["status"] == "ready"


def test_unfinished_sources_resume_on_startup(notebook):
    """Server tắt giữa chừng: lần khởi động sau xử lý tiếp nguồn còn 'processing'."""
    from fastapi.testclient import TestClient

    from app.db import new_id, now_iso
    from app.main import app

    sid, ts = new_id(), now_iso()
    conn = connect()
    try:
        with conn:
            conn.execute(
                "INSERT INTO sources (id, notebook_id, type, title, status, created_at, updated_at)"
                " VALUES (?, ?, 'text', 'Dở dang', 'processing', ?, ?)",
                (sid, notebook["id"], ts, ts),
            )
            conn.execute(
                "INSERT INTO source_contents (source_id, text) VALUES (?, ?)",
                (sid, "Nội dung chưa kịp xử lý về Phú Quốc."),
            )
    finally:
        conn.close()

    with TestClient(app, base_url="http://127.0.0.1:8000") as fresh:
        src = wait_for_source(fresh, sid)
        assert src["status"] == "ready"
        assert src["chunk_count"] == 1


def test_url_rename_during_processing_is_kept(client, notebook, web, monkeypatch):
    """Đổi tên nguồn URL khi đang xử lý: không bị tiêu đề trang ghi đè."""
    gate = threading.Event()
    real = url_mod.extract_url

    def slow(u):
        assert gate.wait(10)
        return real(u)

    monkeypatch.setattr(url_mod, "extract_url", slow)
    sid = add_url(client, notebook["id"], f"{web}/bai-viet").json()["id"]
    client.patch(f"/api/sources/{sid}", json={"title": "Tên của tôi"})
    gate.set()
    src = wait_for_source(client, sid)
    assert src["status"] == "ready", src["error"]
    assert src["title"] == "Tên của tôi"
