"""API nguồn: tải file, dán văn bản, thêm URL, bật/tắt, xem, xoá, xử lý lại."""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import unicodedata
from pathlib import Path, PurePath

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.formparsers import MultiPartException

from ..chat.citation_check import label_for, load_page_labels, page_range_label
from ..config import settings
from ..db import get_db, new_id, now_iso
from ..i18n import current, fmt_num, N_, tr
from ..ingest import FILE_TYPES, UNSUPPORTED_HINTS, IngestError
from ..ingest.url import normalize_url
from ..schemas import (
    ChunkDetail,
    ChunkOut,
    PageStart,
    Source,
    SourceContent,
    SourcesEnabledUpdate,
    SourceUpdate,
    TextSourceCreate,
    UploadResult,
    UrlSourceCreate,
)
from ..services import ingestion
from ..services.textcut import cut_text

router = APIRouter(tags=["sources"])

_SELECT = """
SELECT s.id, s.notebook_id, s.type, s.title, s.status, s.enabled, s.error, s.original_name,
       s.url, s.size_bytes, s.page_count, s.char_count, s.token_estimate, s.ocr_model,
       s.created_at, s.updated_at, (s.file_path IS NOT NULL) AS has_file,
       (SELECT COUNT(*) FROM chunks c WHERE c.source_id = s.id) AS chunk_count
FROM sources s
"""

COPY_BUFFER = 1024 * 1024
MAX_PASTED_CHARS = 2_000_000

# Chữ ký đầu file, để bắt các trường hợp đổi đuôi (vd ảnh đặt tên .pdf).
_ZIP = (b"PK\x03\x04",)
_MAGIC = {"pdf": (b"%PDF-",), "docx": _ZIP, "pptx": _ZIP, "xlsx": _ZIP, "epub": _ZIP, "odt": _ZIP, "ods": _ZIP,
          "odp": _ZIP}
# Ảnh: chữ ký theo đuôi file (WebP = "RIFF....WEBP", kiểm thêm ở dưới).
_IMAGE_MAGIC = {
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".webp": (b"RIFF",),
}
_LABELS = {"pdf": "PDF", "docx": "Word (.docx)", "pptx": "PowerPoint (.pptx)", "xlsx": "Excel (.xlsx)",
           "epub": "EPUB", "odt": "OpenDocument (.odt)", "ods": "OpenDocument (.ods)", "odp": "OpenDocument (.odp)",
           "image": N_("ảnh"), "audio": N_("âm thanh"), "video": "video"}


# ------------------------------------------------------------------ tiện ích


def _row_to_source(row: sqlite3.Row) -> Source:
    data = dict(row)
    data["enabled"] = bool(data["enabled"])
    data["has_file"] = bool(data.get("has_file"))
    if data.get("error"):  # lỗi ghi lúc xử lý nền (câu tiếng Việt gốc): dịch lúc trả về
        data["error"] = tr(data["error"])
    return Source(**data)


def _get_source(db: sqlite3.Connection, source_id: str) -> Source:
    row = db.execute(_SELECT + " WHERE s.id = ?", (source_id,)).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, tr("Không tìm thấy nguồn"))
    return _row_to_source(row)


def _ensure_notebook(db: sqlite3.Connection, notebook_id: str) -> None:
    if db.execute("SELECT 1 FROM notebooks WHERE id = ?", (notebook_id,)).fetchone() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, tr("Không tìm thấy notebook"))


def _touch_notebook(db: sqlite3.Connection, notebook_id: str) -> None:
    db.execute("UPDATE notebooks SET updated_at = ? WHERE id = ?", (now_iso(), notebook_id))


def _insert_source(db: sqlite3.Connection, **fields) -> str:
    sid = fields.pop("id", None) or new_id()
    ts = now_iso()
    fields.update(id=sid, status="processing", enabled=1, created_at=ts, updated_at=ts)
    cols = ", ".join(fields)
    marks = ", ".join("?" for _ in fields)
    db.execute(f"INSERT INTO sources ({cols}) VALUES ({marks})", tuple(fields.values()))
    _touch_notebook(db, fields["notebook_id"])
    return sid


def _format_mb(n_bytes: int) -> str:
    """Số MB, 1 chữ số thập phân theo ngôn ngữ giao diện (12,5 / 12.5); đơn vị nằm trong câu dịch."""
    text = f"{n_bytes / (1024 * 1024):.1f}"
    return text if current() in ("en", "zh") else text.replace(".", ",")


_num = fmt_num  # số có dấu tách hàng nghìn theo ngôn ngữ


def safe_filename(name: str) -> str:
    """Tên hiển thị an toàn: bỏ đường dẫn, ký tự điều khiển; giữ tiếng Việt."""
    name = unicodedata.normalize("NFC", name or "")
    name = PurePath(name.replace("\\", "/")).name
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return name[:200] or "tai-lieu"


def _title_from_filename(name: str) -> str:
    stem = os.path.splitext(name)[0]
    stem = " ".join(stem.replace("_", " ").split())
    return stem[:200] or name


def _file_type_or_error(filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower()
    if ext in FILE_TYPES:
        return FILE_TYPES[ext]
    if ext in UNSUPPORTED_HINTS:
        raise IngestError(tr(UNSUPPORTED_HINTS[ext]))
    supported = ("PDF, DOCX, PPTX, XLSX, EPUB, HTML, ODT, ODS, ODP, TXT, MD, PNG, JPG, WEBP, MP3, M4A, WAV, OGG, FLAC, "
                 "MP4, MOV, WEBM")
    raise IngestError(
        tr('Định dạng "{ext}" không được hỗ trợ. Chỉ nhận: {supported}.', ext=ext or tr("không có đuôi"),
           supported=supported)
    )


class _TooLarge(IngestError):
    """File vượt dung lượng cho phép: mọi file đều bị loại vì lý do này thì trả 413."""


def _save_upload(upload: UploadFile, dest: Path, source_type: str) -> int:
    """Sao chép file tải lên vào dest, dừng ngay khi vượt giới hạn. Trả về số byte."""
    limit = settings.max_upload_bytes
    if source_type == "image":
        limit = min(limit, settings.max_image_mb * 1024 * 1024)
    elif source_type in ("audio", "video"):
        limit = settings.max_media_mb * 1024 * 1024
    size = 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    upload.file.seek(0)
    head = upload.file.read(16)
    magic = _IMAGE_MAGIC.get(dest.suffix.lower()) if source_type == "image" else _MAGIC.get(source_type)
    ok = bool(magic) and head.startswith(magic) if magic else True
    if ok and dest.suffix.lower() == ".webp":
        ok = head[8:12] == b"WEBP"
    if not ok:
        label = tr(_LABELS.get(source_type, source_type))
        raise IngestError(tr("Nội dung file không phải {label} dù có đuôi tương ứng (file hỏng hoặc bị đổi đuôi).",
                             label=label))
    upload.file.seek(0)
    try:
        with open(dest, "wb") as out:
            while chunk := upload.file.read(COPY_BUFFER):
                size += len(chunk)
                if size > limit:
                    raise _TooLarge(
                        tr("File vượt quá dung lượng cho phép ({mb} MB).", mb=limit // (1024 * 1024))
                    )
                out.write(chunk)
    except BaseException:
        ingestion.remove_file_quietly(dest)
        raise
    if size == 0:
        ingestion.remove_file_quietly(dest)
        raise IngestError(tr("File rỗng (0 byte)."))
    return size


# ------------------------------------------------------------------ danh sách / tạo


@router.get("/notebooks/{notebook_id}/sources", response_model=list[Source])
def list_sources(notebook_id: str, db: sqlite3.Connection = Depends(get_db)):
    _ensure_notebook(db, notebook_id)
    rows = db.execute(
        _SELECT + " WHERE s.notebook_id = ? ORDER BY s.created_at, s.rowid", (notebook_id,)
    ).fetchall()
    return [_row_to_source(r) for r in rows]


@router.post(
    "/notebooks/{notebook_id}/sources/upload",
    response_model=UploadResult,
    status_code=status.HTTP_201_CREATED,
)
async def upload_sources(
    notebook_id: str, request: Request, db: sqlite3.Connection = Depends(get_db)
):
    """Tải lên một hoặc nhiều file (trường form "files"). File lỗi không làm hỏng file khác."""
    _ensure_notebook(db, notebook_id)

    # Chặn sớm theo Content-Length để không phải nhận hết một request khổng lồ.
    total_limit = (max(settings.max_upload_bytes, settings.max_media_mb * 1024 * 1024) * settings.max_files_per_upload
                   + 1024 * 1024)
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > total_limit:
        raise HTTPException(
            413,
            tr("Tổng dung lượng tải lên quá lớn ({size} MB). Mỗi file tối đa {mb} MB, tối đa {n} file mỗi lần.",
               size=_format_mb(int(length)), mb=settings.max_upload_mb, n=settings.max_files_per_upload),
        )

    try:
        form = await request.form(max_files=settings.max_files_per_upload, max_fields=20)
    except (MultiPartException, StarletteHTTPException) as exc:
        # Starlette tự đổi MultiPartException thành starlette HTTPException(400)
        # với thông báo tiếng Anh -> dịch lại.
        if isinstance(exc, StarletteHTTPException) and exc.status_code != 400:
            raise
        msg = str(getattr(exc, "detail", None) or exc)
        if "Too many files" in msg:
            msg = tr("Chỉ được tải tối đa {n} file mỗi lần.", n=settings.max_files_per_upload)
        else:
            msg = tr("Dữ liệu tải lên không hợp lệ: {error}", error=msg)
        raise HTTPException(400, msg) from exc

    try:
        uploads = [f for f in form.getlist("files") if isinstance(f, UploadFile)]
        if not uploads:
            raise HTTPException(400, tr('Chưa chọn file nào để tải lên (trường "files").'))

        created_ids: list[str] = []
        rejected: list[dict] = []
        too_large = 0
        for upload in uploads:
            filename = safe_filename(upload.filename or "")
            dest: Path | None = None
            try:
                source_type = _file_type_or_error(filename)
                sid = new_id()
                rel = f"{notebook_id}/{sid}{os.path.splitext(filename)[1].lower()}"
                dest = ingestion.upload_path(rel)
                size = await _run_sync(_save_upload, upload, dest, source_type)
                with db:
                    _insert_source(
                        db,
                        id=sid,
                        notebook_id=notebook_id,
                        type=source_type,
                        title=_title_from_filename(filename),
                        original_name=filename,
                        file_path=rel,
                        size_bytes=size,
                    )
                created_ids.append(sid)
            except IngestError as exc:
                rejected.append({"filename": filename, "error": exc.message})
                too_large += isinstance(exc, _TooLarge)
            except Exception:
                ingestion.remove_file_quietly(dest)
                raise
    finally:
        await form.close()

    for sid in created_ids:
        ingestion.submit(sid)
    created = [_get_source(db, sid) for sid in created_ids]
    if not created:
        detail = rejected[0]["error"] if len(rejected) == 1 else tr("Không file nào hợp lệ.")
        # 413 cho lỗi dung lượng để client dễ phân biệt.
        code = 413 if too_large == len(rejected) else 400
        raise HTTPException(code, detail if len(rejected) == 1 else _join_rejected(detail, rejected))
    return UploadResult(created=created, rejected=rejected)


def _join_rejected(head: str, rejected: list[dict]) -> str:
    return head + " " + "; ".join(f"{r['filename']}: {r['error']}" for r in rejected)


async def _run_sync(fn, *args):
    from starlette.concurrency import run_in_threadpool

    return await run_in_threadpool(fn, *args)


@router.post(
    "/notebooks/{notebook_id}/sources/text",
    response_model=Source,
    status_code=status.HTTP_201_CREATED,
)
def create_text_source(
    notebook_id: str, body: TextSourceCreate, db: sqlite3.Connection = Depends(get_db)
):
    _ensure_notebook(db, notebook_id)
    from ..ingest.base import clean_text

    text = clean_text(body.text)
    if not text:
        raise HTTPException(422, tr("Nội dung văn bản không được để trống"))
    if len(text) > MAX_PASTED_CHARS:
        raise HTTPException(
            413,
            tr("Văn bản quá dài ({n} ký tự, tối đa {max}). Hãy lưu thành file .txt và tải lên.",
               n=_num(len(text)), max=_num(MAX_PASTED_CHARS)),
        )
    title = body.title or _auto_title(text)
    with db:
        sid = _insert_source(db, notebook_id=notebook_id, type="text", title=title,
                             size_bytes=len(text.encode("utf-8")))
        db.execute(
            "INSERT INTO source_contents (source_id, text) VALUES (?, ?)", (sid, text)
        )
    ingestion.submit(sid)
    return _get_source(db, sid)


def _auto_title(text: str) -> str:
    first_line = text.strip().split("\n", 1)[0].lstrip("#").strip()
    if len(first_line) > 80:
        first_line = cut_text(first_line, 80) + "…"
    return first_line or tr("Văn bản đã dán")


@router.post(
    "/notebooks/{notebook_id}/sources/url",
    response_model=Source,
    status_code=status.HTTP_201_CREATED,
)
def create_url_source(
    notebook_id: str, body: UrlSourceCreate, db: sqlite3.Connection = Depends(get_db)
):
    _ensure_notebook(db, notebook_id)
    try:
        url = normalize_url(body.url)
    except IngestError as exc:
        raise HTTPException(422, exc.message) from exc
    with db:
        # Tiêu đề tạm là URL; khi xử lý xong sẽ thay bằng tiêu đề trang.
        sid = _insert_source(db, notebook_id=notebook_id, type="url", title=url, url=url)
    ingestion.submit(sid)
    return _get_source(db, sid)


# ------------------------------------------------------------------ bật/tắt hàng loạt


@router.patch("/notebooks/{notebook_id}/sources/enabled", response_model=list[Source])
def set_sources_enabled(
    notebook_id: str, body: SourcesEnabledUpdate, db: sqlite3.Connection = Depends(get_db)
):
    _ensure_notebook(db, notebook_id)
    ts = now_iso()
    with db:
        if body.source_ids is None:
            db.execute(
                "UPDATE sources SET enabled = ?, updated_at = ? WHERE notebook_id = ?",
                (int(body.enabled), ts, notebook_id),
            )
        elif body.source_ids:
            marks = ",".join("?" for _ in body.source_ids)
            db.execute(
                f"UPDATE sources SET enabled = ?, updated_at = ? "
                f"WHERE notebook_id = ? AND id IN ({marks})",
                (int(body.enabled), ts, notebook_id, *body.source_ids),
            )
    return list_sources(notebook_id, db)


# ------------------------------------------------------------------ từng nguồn


@router.get("/sources/{source_id}", response_model=Source)
def get_source(source_id: str, db: sqlite3.Connection = Depends(get_db)):
    return _get_source(db, source_id)


@router.patch("/sources/{source_id}", response_model=Source)
def update_source(source_id: str, body: SourceUpdate, db: sqlite3.Connection = Depends(get_db)):
    _get_source(db, source_id)
    changes = body.model_dump(exclude_unset=True)
    if "title" in changes and changes["title"] is None:
        raise HTTPException(422, tr("Tiêu đề không được để trống"))
    if "enabled" in changes:
        if changes["enabled"] is None:
            raise HTTPException(422, tr("Giá trị bật/tắt không hợp lệ"))
        changes["enabled"] = int(changes["enabled"])
    if changes:
        cols = ", ".join(f"{k} = ?" for k in changes)  # chỉ title/enabled
        with db:
            db.execute(
                f"UPDATE sources SET {cols}, updated_at = ? WHERE id = ?",
                (*changes.values(), now_iso(), source_id),
            )
    return _get_source(db, source_id)


@router.get("/sources/{source_id}/content", response_model=SourceContent)
def get_source_content(source_id: str, db: sqlite3.Connection = Depends(get_db)):
    source = _get_source(db, source_id)
    content = db.execute(
        "SELECT text, page_map, page_labels FROM source_contents WHERE source_id = ?", (source_id,)
    ).fetchone()
    if source.status != "ready" or content is None:
        raise HTTPException(409, tr("Nguồn chưa xử lý xong hoặc đã gặp lỗi."))
    chunks = db.execute(
        "SELECT id, position, char_start, char_end, page, page_end, heading, token_estimate"
        " FROM chunks WHERE source_id = ? ORDER BY position",
        (source_id,),
    ).fetchall()
    labels = _loads_list(content["page_labels"])
    pages = [
        PageStart(offset=int(o), page=int(p), label=label_for(int(p), labels) or str(p))
        for o, p in (_loads_list(content["page_map"]) or [])
    ]
    return SourceContent(
        source=source,
        text=content["text"],
        chunks=[
            ChunkOut(**dict(c), page_label=page_range_label(c["page"], c["page_end"], labels))
            for c in chunks
        ],
        pages=pages,
    )


def _loads_list(value: str | None) -> list | None:
    if not value:
        return None
    try:
        data = json.loads(value)
    except ValueError:
        return None
    return data if isinstance(data, list) else None


@router.post("/sources/{source_id}/reprocess", response_model=Source)
def reprocess_source(source_id: str, db: sqlite3.Connection = Depends(get_db)):
    source = _get_source(db, source_id)
    if ingestion.is_active(source_id):
        raise HTTPException(409, tr("Nguồn đang được xử lý."))
    if source.type in ingestion.FILE_SOURCE_TYPES:
        row = db.execute("SELECT file_path FROM sources WHERE id = ?", (source_id,)).fetchone()
        has_file = bool(row["file_path"]) and ingestion.upload_path(row["file_path"]).is_file()
        # Không còn file gốc thì vẫn chia đoạn lại được từ phần chữ đã trích lần trước.
        if not has_file and not ingestion.has_stored_text(db, source_id):
            raise HTTPException(409, tr("File gốc không còn trên ổ đĩa. Hãy xoá nguồn và tải lên lại."))
    with db:
        db.execute(
            "UPDATE sources SET status = 'processing', error = NULL, updated_at = ? WHERE id = ?",
            (now_iso(), source_id),
        )
    ingestion.submit(source_id)
    return _get_source(db, source_id)


@router.post("/sources/{source_id}/free-original", response_model=Source)
def free_source_original(source_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Bỏ file gốc của một nguồn đã xử lý xong (giữ nguyên nội dung chữ, trích dẫn, số trang)."""
    source = _get_source(db, source_id)
    if source.has_file:
        if source.status != "ready":
            raise HTTPException(409, tr("Nguồn chưa xử lý xong, chưa bỏ file gốc được."))
        from ..services import storage

        storage.free_source(db, source_id)
    return _get_source(db, source_id)


@router.delete("/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(source_id: str, db: sqlite3.Connection = Depends(get_db)):
    row = db.execute(
        "SELECT notebook_id, file_path FROM sources WHERE id = ?", (source_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, tr("Không tìm thấy nguồn"))
    with db:
        db.execute("DELETE FROM sources WHERE id = ?", (source_id,))  # cascade chunks/FTS
        _touch_notebook(db, row["notebook_id"])
    if row["file_path"]:
        ingestion.remove_file_quietly(ingestion.upload_path(row["file_path"]))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/chunks/{chunk_id}", response_model=ChunkDetail)
def get_chunk(chunk_id: int, db: sqlite3.Connection = Depends(get_db)):
    row = db.execute(
        "SELECT id, source_id, notebook_id, position, content, char_start, char_end, page,"
        " page_end, heading, token_estimate FROM chunks WHERE id = ?",
        (chunk_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, tr("Không tìm thấy đoạn trích"))
    labels = load_page_labels(db, [row["source_id"]]).get(row["source_id"])
    return ChunkDetail(**dict(row), page_label=page_range_label(row["page"], row["page_end"], labels))


def remove_notebook_files(notebook_id: str) -> None:
    """Gọi khi xoá notebook: dọn thư mục data/uploads/<notebook_id>."""
    folder = settings.uploads_dir / notebook_id
    if folder.is_dir() and folder.resolve().parent == settings.uploads_dir.resolve():
        shutil.rmtree(folder, ignore_errors=True)
