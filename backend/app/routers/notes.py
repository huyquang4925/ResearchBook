"""Ghi chú: tạo / sửa / xoá, "Lưu vào ghi chú" từ một câu trả lời chat, và tải về (.md / .txt / .docx; Bản trình bày
thêm .pptx). Tải về theo cùng quy tắc khoá notebook như mọi API khác (NotebookLockMiddleware: vé qua header hoặc
?unlock=), thông báo lỗi theo ?lang= / X-RB-Lang."""

from __future__ import annotations

import json
import re
import sqlite3

from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from ..providers.registry import ModelRegistry, get_registry
from ..studio import audio as audio_mod

from ..chat.citation_check import refresh_citations
from ..db import get_db, new_id, now_iso
from ..i18n import tr
from ..schemas import Note, NoteCreate, NoteUpdate
from ..services.textcut import cut_text
from ..studio.export import ascii_filename, export_lang, note_to_markdown, note_to_text, safe_filename

router = APIRouter(tags=["notes"])

_COLS = "id, notebook_id, kind, title, content, citations, message_id, meta, created_at, updated_at"
_CITE = re.compile(r"\[\d{1,3}(?:\s*[,;–-]\s*\d{1,3})*\]")
_MD = re.compile(r"</?(?:u|ins|s|del|strike)>|[#*_`>|~]+", re.I)


def _note(row: sqlite3.Row, db: sqlite3.Connection) -> Note:
    data = dict(row)
    try:
        data["citations"] = json.loads(data["citations"]) if data["citations"] else None
    except ValueError:
        data["citations"] = None
    data["citations"] = refresh_citations(db, data["citations"])
    try:
        data["meta"] = json.loads(data["meta"]) if data.get("meta") else None
    except ValueError:
        data["meta"] = None
    return Note(**data)


def _get(db: sqlite3.Connection, note_id: str) -> Note:
    row = db.execute(f"SELECT {_COLS} FROM notes WHERE id = ?", (note_id,)).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, tr("Không tìm thấy ghi chú"))
    return _note(row, db)


def _ensure_notebook(db: sqlite3.Connection, notebook_id: str) -> None:
    if db.execute("SELECT 1 FROM notebooks WHERE id = ?", (notebook_id,)).fetchone() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, tr("Không tìm thấy notebook"))


def title_from_text(text: str, fallback: str | None = None, limit: int = 80) -> str:
    """Tiêu đề tự động: dòng có chữ đầu tiên, bỏ markdown và trích dẫn."""
    for line in text.splitlines():
        t = " ".join(_MD.sub(" ", _CITE.sub("", line)).split()).strip(" -:.")
        if len(t) >= 3:
            if len(t) > limit:
                t = cut_text(t, limit) + "…"
            return t
    return fallback or tr("Ghi chú mới")


def _insert(db, notebook_id, *, kind, title, content, citations=None, message_id=None) -> str:
    nid, ts = new_id(), now_iso()
    with db:
        db.execute(
            "INSERT INTO notes (id, notebook_id, kind, title, content, citations, message_id,"
            " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (nid, notebook_id, kind, title, content,
             json.dumps(citations, ensure_ascii=False) if citations else None, message_id, ts, ts),
        )
        db.execute("UPDATE notebooks SET updated_at = ? WHERE id = ?", (ts, notebook_id))
    return nid


@router.get("/notebooks/{notebook_id}/notes", response_model=list[Note])
def list_notes(notebook_id: str, db: sqlite3.Connection = Depends(get_db)):
    _ensure_notebook(db, notebook_id)
    rows = db.execute(
        f"SELECT {_COLS} FROM notes WHERE notebook_id = ? ORDER BY updated_at DESC, rowid DESC",
        (notebook_id,),
    ).fetchall()
    return [_note(r, db) for r in rows]


@router.post("/notebooks/{notebook_id}/notes", response_model=Note, status_code=201)
def create_note(notebook_id: str, body: NoteCreate, db: sqlite3.Connection = Depends(get_db)):
    _ensure_notebook(db, notebook_id)
    title = " ".join((body.title or "").split()) or title_from_text(body.content)
    nid = _insert(db, notebook_id, kind=body.kind, title=title, content=body.content)
    return _get(db, nid)


@router.post("/messages/{message_id}/save-as-note", response_model=Note, status_code=201)
def save_message_as_note(message_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Lưu câu trả lời (kèm trích dẫn) thành ghi chú. Bấm lại lần nữa trả về ghi chú đã có."""
    msg = db.execute(
        "SELECT id, notebook_id, role, content, citations, status, reply_to FROM messages WHERE id = ?",
        (message_id,),
    ).fetchone()
    if msg is None:
        raise HTTPException(404, tr("Không tìm thấy tin nhắn"))
    if msg["role"] != "assistant" or not msg["content"].strip():
        raise HTTPException(422, tr("Chỉ lưu được câu trả lời đã có nội dung"))
    existing = db.execute(f"SELECT {_COLS} FROM notes WHERE message_id = ?", (message_id,)).fetchone()
    if existing is not None:
        return _note(existing, db)
    question = None
    if msg["reply_to"]:
        q = db.execute("SELECT content FROM messages WHERE id = ?", (msg["reply_to"],)).fetchone()
        question = q["content"] if q else None
    title = title_from_text(question or msg["content"], fallback=tr("Câu trả lời đã lưu"))
    try:
        citations = json.loads(msg["citations"]) if msg["citations"] else None
    except ValueError:
        citations = None
    nid = _insert(db, msg["notebook_id"], kind="chat", title=title, content=msg["content"],
                  citations=citations, message_id=message_id)
    return _get(db, nid)


@router.get("/notes/{note_id}", response_model=Note)
def get_note(note_id: str, db: sqlite3.Connection = Depends(get_db)):
    return _get(db, note_id)


@router.patch("/notes/{note_id}", response_model=Note)
def update_note(note_id: str, body: NoteUpdate, db: sqlite3.Connection = Depends(get_db)):
    note = _get(db, note_id)
    changes = body.model_dump(exclude_unset=True)
    if "title" in changes and changes["title"] is None:
        raise HTTPException(422, tr("Tiêu đề không được để trống"))
    if "content" in changes and changes["content"] is None:
        changes.pop("content")
    if changes:
        ts = now_iso()
        cols = ", ".join(f"{k} = ?" for k in changes)  # chỉ title/content
        with db:
            db.execute(f"UPDATE notes SET {cols}, updated_at = ? WHERE id = ?", (*changes.values(), ts, note_id))
            db.execute("UPDATE notebooks SET updated_at = ? WHERE id = ?", (ts, note.notebook_id))
    return _get(db, note_id)


MEDIA_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MEDIA_PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


def _export_input(db: sqlite3.Connection, note_id: str) -> tuple[Note, dict, str | None, str]:
    """(ghi chú, dữ liệu ghi chú, tên notebook, ngôn ngữ khung file). Khung file (Nguồn trích dẫn, Xuất từ...) cùng
    ngôn ngữ với nội dung ghi chú, không theo ngôn ngữ giao diện."""
    note = _get(db, note_id)
    nb = db.execute("SELECT title, answer_lang FROM notebooks WHERE id = ?", (note.notebook_id,)).fetchone()
    data = note.model_dump()
    return note, data, nb["title"] if nb else None, export_lang(data, nb["answer_lang"] if nb else None)


def _download(content: bytes, title: str, ext: str, media_type: str) -> Response:
    disposition = (
        f'attachment; filename="{ascii_filename(title, ext)}"; '
        f"filename*=UTF-8''{quote(safe_filename(title, ext))}"
    )
    return Response(content=content, media_type=media_type, headers={"Content-Disposition": disposition})


@router.get("/notes/{note_id}/export.md", response_class=Response,
            responses={200: {"content": {"text/markdown": {}}}})
def export_note_markdown(note_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Tải ghi chú về dạng Markdown, kèm danh sách nguồn trích dẫn (tên nguồn, trang, đoạn trích)."""
    note, data, nb_title, lang = _export_input(db, note_id)
    text = note_to_markdown(data, nb_title, lang)
    return _download(text.encode("utf-8"), note.title, ".md", "text/markdown; charset=utf-8")


@router.get("/notes/{note_id}/export.txt", response_class=Response,
            responses={200: {"content": {"text/plain": {}}}})
def export_note_text(note_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Tải ghi chú về dạng văn bản thuần (.txt): bỏ ký hiệu Markdown, giữ [n] và danh sách nguồn trích dẫn."""
    note, data, nb_title, lang = _export_input(db, note_id)
    return _download(note_to_text(data, nb_title, lang).encode("utf-8"), note.title, ".txt",
                     "text/plain; charset=utf-8")


@router.get("/notes/{note_id}/export.docx", response_class=Response,
            responses={200: {"content": {MEDIA_DOCX: {}}}})
def export_note_docx(note_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Tải ghi chú về dạng Word (.docx): tiêu đề, mục, danh sách, bảng, chữ đậm / nghiêng, nguồn trích dẫn ở cuối."""
    from ..studio.docx_export import note_to_docx

    note, data, nb_title, lang = _export_input(db, note_id)
    return _download(note_to_docx(data, nb_title, lang), note.title, ".docx", MEDIA_DOCX)


@router.get("/notes/{note_id}/export.pptx", response_class=Response,
            responses={200: {"content": {MEDIA_PPTX: {}}}})
def export_note_pptx(note_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Tải Bản trình bày về dạng PowerPoint (.pptx). Chỉ ghi chú loại "presentation" (loại khác: 400)."""
    from ..studio.pptx_export import DeckError, build_pptx

    note, data, nb_title, lang = _export_input(db, note_id)
    if note.kind != "presentation":
        raise HTTPException(400, tr("Chỉ bản trình bày mới tải về được dạng PowerPoint (.pptx)."))
    try:
        content = build_pptx(data, nb_title, lang)
    except DeckError as exc:
        raise HTTPException(422, tr("Bản trình bày chưa có trang chiếu nào để xuất.")) from exc
    return _download(content, note.title, ".pptx", MEDIA_PPTX)


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: str, db: sqlite3.Connection = Depends(get_db)):
    note = _get(db, note_id)
    with db:
        db.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    audio_mod.audio_path(note.notebook_id, note.id).unlink(missing_ok=True)   # Tóm tắt âm thanh: xoá luôn tệp MP3
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ Tóm tắt âm thanh


@router.get("/notes/{note_id}/audio")
def note_audio(note_id: str, download: bool = False, db: sqlite3.Connection = Depends(get_db)):
    """Tệp MP3 của ghi chú Tóm tắt âm thanh (hỗ trợ tua - Range). download=true: tải về với tên dễ đọc."""
    note = _get(db, note_id)
    path = audio_mod.audio_path(note.notebook_id, note.id)
    if note.kind != "audio" or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, tr("Ghi chú này chưa có âm thanh"))
    name = safe_filename(note.title, ".mp3")
    headers = {"Content-Disposition": f"attachment; filename=\"{ascii_filename(note.title, '.mp3')}\"; "
                                      f"filename*=UTF-8''{quote(name)}"} if download else {}
    return FileResponse(path, media_type="audio/mpeg", headers={**headers, "Cache-Control": "no-cache"})


class DeckThemeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    theme: str = Field(pattern="^(clean|midnight|editorial|vivid|custom)$")
    prompt: str | None = Field(default=None, max_length=600)
    model: str | None = Field(default=None, max_length=200)


@router.put("/notes/{note_id}/deck-theme", response_model=Note)
async def set_deck_theme(note_id: str, body: DeckThemeUpdate, db: sqlite3.Connection = Depends(get_db),
                         registry: ModelRegistry = Depends(get_registry)):
    """Đổi giao diện của Bản trình bày (dùng khi tải .pptx và xem trước). Tuỳ chỉnh với mô tả mới: AI thiết kế lại
    màu / phông (một lần gọi nhỏ bằng model Studio của notebook); mô tả không đổi thì dùng lại thiết kế đã có."""
    from ..providers.registry import ModelError
    from ..services import budget
    from ..studio.service import redesign_theme
    from .studio import _fit_level, deck_theme_choice, studio_model

    note = _get(db, note_id)
    if note.kind != "presentation":
        raise HTTPException(400, tr("Chỉ bản trình bày mới đổi được giao diện slide."))
    meta = dict(note.meta or {})
    choice = deck_theme_choice(body.theme, body.prompt)
    old = meta.get("deck_theme") if isinstance(meta.get("deck_theme"), dict) else {}
    if choice["id"] == "custom":
        if old.get("id") == "custom" and old.get("prompt") == choice["prompt"] and old.get("spec") \
                and not old.get("fallback"):
            choice = old
        else:
            nb = db.execute("SELECT studio_model FROM notebooks WHERE id = ?", (note.notebook_id,)).fetchone()
            try:
                info, provider = studio_model(registry, body.model, nb["studio_model"] if nb else None)
            except ModelError as exc:
                raise HTTPException(404 if exc.code == "unknown_model" else 409, exc.message) from exc
            st = budget.status(db)
            if st.blocked_for(info.provider):
                raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, st.message_for(info.provider))
            choice = await redesign_theme(note.notebook_id, info, provider, _fit_level(info, "low"),
                                          choice["prompt"], str(meta.get("lang") or "vi"))
    meta["deck_theme"] = choice
    with db:
        db.execute("UPDATE notes SET meta = ? WHERE id = ?", (json.dumps(meta, ensure_ascii=False), note.id))
    return _get(db, note.id)


class AudioRedo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tts_model: str | None = Field(default=None, max_length=80)
    voices: dict[str, str] | None = None


@router.post("/notes/{note_id}/audio", response_model=Note)
async def redo_note_audio(note_id: str, body: AudioRedo, db: sqlite3.Connection = Depends(get_db),
                          registry: ModelRegistry = Depends(get_registry)):
    """Đọc lại kịch bản đã lưu thành giọng nói (lần trước lỗi, hoặc muốn đổi giọng / model đọc)."""
    from ..services import budget
    from ..studio.service import StudioError, synthesize_audio
    from .studio import _clean_voices, gemini_tts

    note = _get(db, note_id)
    if note.kind != "audio":
        raise HTTPException(400, tr("Chỉ ghi chú Tóm tắt âm thanh mới đọc thành giọng nói được."))
    provider, reason = gemini_tts(registry)
    if provider is None:
        raise HTTPException(409, reason)
    st = budget.status(db)
    if st.blocked_for("gemini"):
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, st.message_for("gemini"))
    meta = dict(note.meta or {})
    old = meta.get("audio") or {}
    model = body.tts_model if body.tts_model in audio_mod.TTS_MODELS else old.get("tts_model") or audio_mod.DEFAULT_MODEL
    voices = _clean_voices(body.voices) or _clean_voices(old.get("voices"))
    style = meta.get("style") or old.get("style") or "dialogue"
    try:
        # Ngôn ngữ kịch bản: meta "lang" (ghi chú cũ không có -> đoán theo tên người dẫn trong kịch bản).
        _, audio_meta, _ = await synthesize_audio(
            note.notebook_id, note.id, note.content, style, model, voices, provider.api_key,
            getattr(provider, "base_url", None) or "https://generativelanguage.googleapis.com",
            lang=meta.get("lang"))
    except StudioError as exc:
        raise HTTPException(502 if exc.code not in ("auth", "rate_limit") else 409, exc.message) from exc
    meta["audio"] = audio_meta
    meta.pop("audio_error", None)
    with db:
        db.execute("UPDATE notes SET meta = ?, updated_at = ? WHERE id = ?",
                   (json.dumps(meta, ensure_ascii=False), now_iso(), note.id))
    return _get(db, note.id)
