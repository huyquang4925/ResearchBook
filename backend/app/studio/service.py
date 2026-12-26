"""Chạy một tác vụ Studio (tóm tắt, FAQ, mục lục, dòng thời gian, hướng dẫn học, bài kiểm tra,
sơ đồ tư duy, báo cáo, bản trình bày). MỌI tác vụ (kể cả tóm tắt) nhận thêm YÊU CẦU / CHỦ ĐỀ người dùng nhập ở hộp
thoại (AI bám sát, xem prompts.topic_block); sơ đồ tư duy / báo cáo / bản trình bày BẮT BUỘC có; bài kiểm tra nhận thêm
SỐ CÂU (5-50), bản trình bày SỐ TRANG CHIẾU (5-20).

Chiến lược:
- "single": toàn bộ nguồn đang bật vừa với một lần gọi -> gửi hết, AI viết luôn kết quả.
- "map_reduce": nguồn quá dài -> chia các đoạn (theo thứ tự trong nguồn) thành nhiều phần
  vừa ngân sách; mỗi phần AI ghi chú lại (map, chạy song song có giới hạn); sau đó AI gộp
  các ghi chú thành kết quả cuối (reduce). Ghi chú quá dài thì gộp thêm một tầng.

Mọi phần dùng CHUNG bảng đánh số [n] (đánh số trên toàn bộ đoạn trước khi chia), nên trích
dẫn trong kết quả cuối vẫn trỏ đúng đoạn gốc và được ánh xạ như chat.

Ngôn ngữ đầu ra (StudioRequest.lang: vi / en / fr / zh / es / de) do routers/studio.py chọn theo "Ngôn ngữ trả lời" của notebook:
prompt, nhãn định dạng, tên người dẫn podcast và tiêu đề ghi chú đều theo ngôn ngữ đó (xem prompts.py); meta ghi chú
lưu "lang" (đọc lại giọng nói, xuất Markdown dùng lại).

Event SSE (POST /notebooks/{id}/studio/{task}):
    start     {task, title, model_id, model_label, reasoning_level, strategy, parts, source_count, lang}
    progress  {stage: "map"|"reduce"|"write", done, total, message}
    token     {text}                (chỉ ở bước viết kết quả cuối)
    citations {citations, invalid}
    usage     {input_tokens, output_tokens, ...}   (cộng dồn mọi lần gọi)
    done      {note_id, note}
    error     {code, message, retry_with_other_model, alternatives}
Huỷ giữa chừng (đóng kết nối): dừng mọi lần gọi AI đang chạy, không lưu gì.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import sqlite3
import time
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import anyio

from ..chat.citation_check import load_page_labels
from ..chat.citations import map_citations
from ..chat.prompts import SourceRef, format_sources, number_chunks
from ..chat.service import sse
from ..config import settings
from ..db import connect, new_id, now_iso
from ..i18n import tr
from ..providers.base import ChatMessage, LLMProvider, ProviderError, StreamEvent
from ..providers.model_info import ModelInfo
from ..providers.pricing import usage_cost
from ..retrieval import RetrievedChunk, resolve_scope
from ..retrieval.base import Scope
from ..retrieval.service import _full
from ..services import budget
from ..services.chunker import estimate_tokens
from . import audio as audio_mod
from . import deck_design
from .deck_design import CUSTOM as CUSTOM_THEME
from .prompts import (DEFAULT_LANG, FLASH_DEFAULT, TASKS, Task, map_prompt, merge_prompt, note_title, out_lang,
                      reduce_prompt, system_prompt, task_instructions)

log = logging.getLogger("researchbook.studio")

# Ngân sách cho phần nguồn trong MỘT lần gọi (token ước lượng).
DEFAULT_PART_BUDGET = 60_000
PART_SHARE_OF_WINDOW = 0.4          # tối đa 40% context window cho nguồn mỗi lần gọi
MIN_PART_BUDGET = 2_000
MAP_CONCURRENCY = 3                 # số phần chạy song song (máy yếu / hạn mức API)
MAX_PARTS = 40                      # quá nhiều phần: báo lỗi thay vì đốt tiền
MAP_OUTPUT_TOKENS = 4_000
FINAL_OUTPUT_TOKENS = 16_000
LONG_REPORT_OUTPUT_TOKENS = 24_000  # Báo cáo "Dài hơn" (tới ~4.500 từ + phần suy luận)
THEME_OUTPUT_TOKENS = 1_500         # AI thiết kế giao diện Tuỳ chỉnh của bản trình bày (một object JSON nhỏ)
QUIZ_TOKENS_PER_QUESTION = 260      # bài kiểm tra 50 câu cần nhiều chữ hơn mặc định
FLASH_TOKENS_PER_CARD = 160
REDUCE_BUDGET_SHARE = 0.8           # ghi chú gộp vượt mức này của ngân sách -> gộp thêm tầng


class StudioError(Exception):
    def __init__(self, code: str, message: str, provider_error: ProviderError | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.provider_error = provider_error


@dataclass
class StudioRequest:
    notebook_id: str
    task: Task
    model: ModelInfo
    provider: LLMProvider
    reasoning_level: str | None             # mức cho bước viết kết quả (đã quy về mức model có)
    part_budget: int | None = None          # để test; None = tự tính theo model
    alternatives: Sequence[ModelInfo] = field(default_factory=tuple)
    topic: str | None = None                # chủ đề / định hướng người dùng mô tả
    count: int | None = None                # số câu (bài kiểm tra)
    # Mức cho bước đọc từng phần / gộp ghi chú của nguồn dài (rẻ hơn bước viết kết quả). None = như trên.
    map_reasoning_level: str | None = None
    # Tóm tắt âm thanh: số phút, kiểu ("dialogue" | "narration"), giọng, model đọc + key Gemini.
    minutes: int | None = None
    audio_style: str | None = None
    voices: dict[str, str] = field(default_factory=dict)
    tts_model: str | None = None
    tts_key: str | None = None
    tts_base_url: str = "https://generativelanguage.googleapis.com"
    tts_transport: object = None            # để test
    # Ngôn ngữ đầu ra (vi / en / fr / zh / es / de). lang_auto: notebook để "Mặc định" (người dùng ghi rõ ngôn ngữ khác trong phần
    # mô tả thì AI theo đó).
    lang: str = DEFAULT_LANG
    lang_auto: bool = False
    template_id: str | None = None
    source_ids: tuple[str, ...] | None = None
    source_title: str | None = None
    extra_meta: dict = field(default_factory=dict)
    # Báo cáo: độ dài "short" | "default" | "long". Bản trình bày: giao diện {"id": ..., "prompt": ...} (lưu vào meta
    # "deck_theme"; "custom" chưa có "spec" thì AI thiết kế trước khi viết - xem _design_theme).
    length: str | None = None
    deck_theme: dict | None = None

    @property
    def design(self) -> str | None:
        """Mô tả giao diện Tuỳ chỉnh (gửi kèm yêu cầu viết slide để AI theo giọng văn / đối tượng người xem)."""
        theme = self.deck_theme or {}
        return theme.get("prompt") if theme.get("id") == CUSTOM_THEME else None

    @property
    def instructions(self) -> str:
        return task_instructions(self.task, self.topic, self.count, self.minutes, self.audio_style, self.lang,
                                 self.lang_auto, length=self.length, design=self.design)

    @property
    def final_tokens(self) -> int:
        if self.task.key == "quiz":
            wanted = max(FINAL_OUTPUT_TOKENS, (self.count or 10) * QUIZ_TOKENS_PER_QUESTION + 2_000)
        elif self.task.key == "flashcards":
            wanted = max(FINAL_OUTPUT_TOKENS, (self.count or FLASH_DEFAULT) * FLASH_TOKENS_PER_CARD + 2_000)
        elif self.task.key == "report" and self.length == "long":
            wanted = LONG_REPORT_OUTPUT_TOKENS
        else:
            wanted = FINAL_OUTPUT_TOKENS
        # Không xin quá giới hạn của model (hãng báo lỗi 400 khi max_tokens vượt mức model cho phép).
        cap = self.model.max_output_tokens
        return min(wanted, cap) if cap else wanted


def part_budget_for(model: ModelInfo) -> int:
    budget = settings.full_context_max_tokens or DEFAULT_PART_BUDGET
    budget = min(budget, DEFAULT_PART_BUDGET * 4)
    if model.context_window:
        budget = min(budget, int(model.context_window * PART_SHARE_OF_WINDOW))
    return max(budget, MIN_PART_BUDGET)


def split_parts(refs: list[SourceRef], budget: int) -> list[list[SourceRef]]:
    """Chia đoạn (giữ thứ tự) thành các phần có tổng token <= budget."""
    parts: list[list[SourceRef]] = []
    current: list[SourceRef] = []
    used = 0
    for ref in refs:
        tokens = ref.chunk.token_estimate or estimate_tokens(ref.chunk.content)
        if current and used + tokens > budget:
            parts.append(current)
            current, used = [], 0
        current.append(ref)
        used += tokens
    if current:
        parts.append(current)
    return parts


class _Usage:
    def __init__(self) -> None:
        self.data: dict[str, float] = {}
        self.calls = 0
        self.recorded = False

    def add(self, ev: StreamEvent) -> None:
        if ev.usage:
            for k, v in ev.usage.as_dict().items():
                self.data[k] = self.data.get(k, 0) + v


async def _call(req: StudioRequest, messages: list[ChatMessage], usage: _Usage, max_tokens: int,
                on_token=None, *, light: bool = False, system: str | None = None) -> str:
    """Một lần gọi AI. Trả về toàn bộ chữ; lỗi -> StudioError.
    light=True: bước đọc từng phần / gộp ghi chú -> dùng mức suy luận nhẹ (map_reasoning_level)."""
    usage.calls += 1
    out: list[str] = []
    level = (req.map_reasoning_level or req.reasoning_level) if light else req.reasoning_level
    stream = req.provider.stream_chat(messages, system or system_prompt(req.lang), req.model,  # type: ignore[arg-type]
                                      level, max_output_tokens=max_tokens)
    try:
        async for ev in stream:
            if ev.type == "token":
                out.append(ev.text)
                if on_token:
                    await on_token(ev.text)
            elif ev.type == "usage":
                usage.add(ev)
            elif ev.type == "error" and ev.error:
                raise StudioError(ev.error.code, ev.error.message, ev.error)
    finally:
        aclose = getattr(stream, "aclose", None)
        if aclose:
            with anyio.move_on_after(5, shield=True):
                try:
                    await aclose()
                except Exception:  # noqa: BLE001
                    pass
    return "".join(out).strip()


_FENCED = re.compile(r"^```(?P<language>[\w-]*)[ \t]*\n(?P<body>.*)\n```[ \t]*$", re.S)

def unwrap_fence(content: str, *, markdown_only: bool = False) -> str:
    """Model đôi khi bọc CẢ kết quả trong một khối mã (```markdown ... ```): bỏ lớp bọc để giao diện và bản xuất
    (.pptx, .docx) đọc đúng định dạng. Khối mã nằm GIỮA bài thì giữ nguyên.
    Với mẫu prompt, markdown_only giữ nguyên khối mã có ngôn ngữ lập trình."""
    m = _FENCED.match(content.strip())
    if not m or "\n```" in m.group("body"):
        return content
    if markdown_only and m.group("language").lower() not in ("", "md", "markdown"):
        return content
    return m.group("body").strip()


def _source_turn(refs: Sequence[SourceRef], labels: dict[str, list[str]], instructions: str) -> str:
    return f"{format_sources(refs, labels)}\n\n{instructions}"


def _notes_turn(notes: Sequence[str], instructions: str) -> str:
    body = "\n\n".join(f"### Phần {i}\n{n}" for i, n in enumerate(notes, start=1)  # i18n-ignore: prompt
                       if n and n != "(không có)")  # i18n-ignore: prompt
    escaped = body.replace("<", "&lt;").replace(">", "&gt;")
    return f"<notes>\n{escaped}\n</notes>\n\n{instructions}"


def _load(notebook_id: str, source_ids: Sequence[str] | None = None
          ) -> tuple[list[RetrievedChunk], int, dict[str, list[str]]]:
    conn = connect()
    try:
        if source_ids is None:
            scope, _ = resolve_scope(conn, notebook_id)
        else:
            marks = ",".join("?" for _ in source_ids)
            rows = conn.execute(
                f"SELECT id FROM sources WHERE notebook_id = ? AND status = 'ready' AND id IN ({marks})"
                " ORDER BY created_at, rowid", (notebook_id, *source_ids)).fetchall() if source_ids else []
            scope = Scope(notebook_id, tuple(r["id"] for r in rows))
        chunks = _full(conn, scope) if scope.source_ids else []
        labels = load_page_labels(conn, scope.source_ids)
        return chunks, len(scope.source_ids), labels
    finally:
        conn.close()


def _save_note(conn: sqlite3.Connection, req: StudioRequest, content: str, citations: list[dict],
               meta: dict, nid: str | None = None) -> dict:
    nid, ts = nid or new_id(), now_iso()
    # Tiêu đề ghi chú lưu trong DB là NỘI DUNG (theo ngôn ngữ đầu ra, không theo ngôn ngữ giao diện).
    if req.task.key == "custom":
        stamp = note_title("custom", req.lang).rsplit(" · ", 1)[-1]
        title = f"{req.task.title} · {req.source_title or stamp}"[:200]
    else:
        title = note_title(req.task.key, req.lang, req.count, req.minutes)
    with conn:
        conn.execute(
            "INSERT INTO notes (id, notebook_id, kind, title, content, citations, meta, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (nid, req.notebook_id, req.task.key, title, content,
             json.dumps(citations, ensure_ascii=False), json.dumps(meta, ensure_ascii=False), ts, ts),
        )
        conn.execute("UPDATE notebooks SET updated_at = ? WHERE id = ?", (ts, req.notebook_id))
    return {"id": nid, "title": title, "kind": req.task.key}


async def run_studio(req: StudioRequest) -> AsyncIterator[str]:
    started = time.monotonic()
    usage = _Usage()
    queue: asyncio.Queue[str | None] = asyncio.Queue()

    async def emit(event: str, data: dict) -> None:
        await queue.put(sse(event, data))

    async def work() -> None:
        try:
            chunks, source_count, labels = await asyncio.to_thread(_load, req.notebook_id, req.source_ids)
            if not chunks:
                raise StudioError("no_sources", tr("Chưa có nguồn nào đang bật và đã xử lý xong. "
                                                   "Hãy thêm hoặc bật nguồn trước."))
            refs = number_chunks(chunks)
            budget = req.part_budget or part_budget_for(req.model)
            parts = split_parts(refs, budget)
            if len(parts) > MAX_PARTS:
                raise StudioError("too_long", tr("Nguồn quá dài ({n} phần). Hãy tắt bớt nguồn "
                                                 "hoặc chọn model có context lớn hơn.", n=len(parts)))
            strategy = "single" if len(parts) == 1 else "map_reduce"
            await emit("start", {
                "task": req.task.key, "title": tr(req.task.title), "model_id": req.model.id,
                "model_label": req.model.label, "reasoning_level": req.reasoning_level,
                "strategy": strategy, "parts": len(parts), "source_count": source_count, "lang": out_lang(req.lang),
            })

            async def stream_token(text: str) -> None:
                await emit("token", {"text": text})

            if req.task.key == "presentation" and req.deck_theme and req.deck_theme.get("id") == CUSTOM_THEME \
                    and not req.deck_theme.get("spec"):
                await emit("progress", {"stage": "design", "done": 0, "total": 1,
                                        "message": tr("Đang thiết kế giao diện slide…")})
                req.deck_theme = await design_theme(req, req.deck_theme.get("prompt") or "", usage)

            if strategy == "single":
                await emit("progress", {"stage": "write", "done": 0, "total": 1,
                                        "message": tr("Đang viết kết quả…")})
                content = await _call(req, [ChatMessage("user", _source_turn(refs, labels, req.instructions))],
                                      usage, req.final_tokens, stream_token)
            else:
                notes = await _map_parts(req, parts, labels, usage, emit)
                content = await _reduce(req, notes, usage, emit, budget, stream_token)
            content = unwrap_fence(content, markdown_only=req.task.key == "custom")

            citations, invalid = map_citations(content, refs, labels)
            meta = {
                "model_id": req.model.id, "reasoning": req.reasoning_level, "strategy": strategy,
                "lang": out_lang(req.lang),
                **({"topic": req.topic} if req.topic else {}), **({"count": req.count} if req.count else {}),
                **({"minutes": req.minutes, "style": req.audio_style} if req.task.key == "audio" else {}),
                **({"template_id": req.template_id, "template": req.task.title} if req.task.key == "custom" else {}),
                **({"source_ids": list(req.source_ids)} if req.source_ids is not None else {}),
                **({"length": req.length} if req.task.key == "report" and req.length else {}),
                **({"deck_theme": req.deck_theme} if req.task.key == "presentation" and req.deck_theme else {}),
                **req.extra_meta,
                "parts": len(parts), "calls": usage.calls, "usage": usage.data,
                "source_count": source_count, "elapsed_ms": int((time.monotonic() - started) * 1000),
            }
            if invalid:
                meta["invalid_citations"] = invalid
            await emit("citations", {"citations": citations, "invalid": invalid})
            cost = usage_cost(req.model.price, usage.data)
            if cost is not None:
                usage.data["cost_usd"] = cost
            _record_cost(req, usage)
            note_id = new_id()
            mp3_path = None
            if req.task.key == "audio":
                try:
                    mp3_path, audio_meta, tts_cost = await _make_audio(req, content, note_id, emit)
                    meta["audio"] = audio_meta
                    if "cost_usd" in usage.data:
                        usage.data["cost_usd"] = round(usage.data["cost_usd"] + tts_cost, 6)
                except StudioError as exc:
                    # Kịch bản đã viết (đã tốn tiền) vẫn được lưu; ghi chú có nút "Đọc lại" (POST /notes/{id}/audio).
                    meta["audio_error"] = exc.message
            await emit("usage", {**usage.data, "calls": usage.calls})
            conn = connect()
            try:
                note = await asyncio.to_thread(_save_note, conn, req, content, citations, meta, note_id)
            except BaseException:
                if mp3_path is not None:
                    mp3_path.unlink(missing_ok=True)
                raise
            finally:
                conn.close()
            await emit("done", {"note_id": note["id"], "note": note})
        except StudioError as exc:
            _record_cost(req, usage)
            retry = exc.provider_error is not None and exc.code not in ("bad_request",)
            others = [m for m in req.alternatives if m.id != req.model.id]
            others.sort(key=lambda m: (m.provider == req.model.provider, not m.cheap))
            await emit("error", {
                "code": exc.code, "message": exc.message, "retry_with_other_model": retry,
                "alternatives": [{"id": m.id, "label": m.label, "provider": m.provider} for m in others[:4]]
                if retry else [],
            })
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Lỗi khi chạy Studio %s", req.task.key)
            await emit("error", {"code": "internal", "message": tr("Đã xảy ra lỗi trong ResearchBook. Hãy thử lại."),
                                 "retry_with_other_model": False, "alternatives": []})
        finally:
            await queue.put(None)

    task = asyncio.create_task(work())
    try:
        while True:
            item = await queue.get()
            if item is None:
                break
            yield item
    finally:
        # Client ngắt kết nối (hoặc xong): huỷ mọi lần gọi AI còn dở.
        if not task.done():
            task.cancel()
            _record_cost(req, usage)
            with anyio.move_on_after(5, shield=True):
                try:
                    await task
                except BaseException:  # noqa: BLE001
                    pass
            log.info("Studio %s bị huỷ sau %.1fs", req.task.key, time.monotonic() - started)


async def synthesize_audio(notebook_id: str, note_id: str, script: str, style: str, model: str,
                           voices: dict[str, str], key: str, base_url: str, progress=None,
                           transport=None, lang: str | None = None) -> tuple[Path, dict, float]:
    """Đọc kịch bản thành giọng nói (Gemini TTS) rồi nén MP3 vào uploads/<notebook>/audio/<note>.mp3.
    Trả về (đường dẫn, meta âm thanh, tiền đọc giọng). Chi phí đọc giọng ghi riêng vào nhật ký chi phí.
    lang: ngôn ngữ kịch bản (tên người dẫn, chỉ dẫn giọng đọc); None -> đoán theo tên người dẫn trong kịch bản."""
    lang = out_lang(lang) if lang else audio_mod.script_lang(script)
    groups = audio_mod.batches(audio_mod.parse_turns(script, style), audio_mod.call_limit(lang))
    if not groups:
        raise StudioError("empty_script", tr("Kịch bản trống, chưa có gì để đọc."))
    if progress:
        await progress(0, len(groups))
    try:
        pcm, t_in, t_out = await audio_mod.synthesize(key, base_url, model, groups, style, voices, progress,
                                                      transport=transport, lang=lang)
    except audio_mod.AudioError as exc:
        raise StudioError(exc.code, exc.message) from exc
    tts_cost = audio_mod.cost(model, t_in, t_out)
    try:
        budget.record("studio", notebook_id=notebook_id, model_id=f"gemini:{model}", provider="gemini",
                      usage={"input_tokens": t_in, "output_tokens": t_out, "cost_usd": tts_cost})
    except Exception:  # noqa: BLE001
        log.exception("Không ghi được chi phí đọc giọng")
    mp3 = await asyncio.to_thread(audio_mod.encode_mp3, pcm)
    path = audio_mod.audio_path(notebook_id, note_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    await asyncio.to_thread(path.write_bytes, mp3)
    meta = {"file": path.name, "seconds": round(audio_mod.seconds(pcm), 1), "bytes": len(mp3),
            "bitrate_kbps": audio_mod.BITRATE_KBPS, "tts_model": model, "style": style,
            "voices": {k: v for k, v in voices.items() if v} or None, "tts_cost_usd": tts_cost,
            "tts_tokens": {"input": t_in, "output": t_out}}
    return path, meta, tts_cost


async def _make_audio(req: StudioRequest, script: str, note_id: str, emit):
    async def progress(done: int, total: int) -> None:
        msg = (tr("Đang đọc thành giọng nói…") if done == 0
               else tr("Đang đọc thành giọng nói ({done}/{total})…", done=done, total=total))
        await emit("progress", {"stage": "audio", "done": done, "total": total, "message": msg})

    return await synthesize_audio(req.notebook_id, note_id, script, req.audio_style or "dialogue",
                                  req.tts_model or audio_mod.DEFAULT_MODEL, req.voices, req.tts_key or "",
                                  req.tts_base_url, progress, transport=req.tts_transport, lang=req.lang)


def _record_cost(req: StudioRequest, usage: _Usage) -> None:
    """Ghi chi phí một lần (các phần đã chạy vẫn tốn tiền dù kết quả bị huỷ/lỗi)."""
    if usage.recorded or not usage.data:
        return
    usage.recorded = True
    data = dict(usage.data)
    if "cost_usd" not in data:
        cost = usage_cost(req.model.price, data)
        if cost is not None:
            data["cost_usd"] = cost
    try:
        budget.record("studio", notebook_id=req.notebook_id, model_id=req.model.id,
                      provider=req.model.provider, usage=data)
    except Exception:  # noqa: BLE001
        log.exception("Không ghi được nhật ký chi phí Studio")


async def _map_parts(req: StudioRequest, parts: list[list[SourceRef]], labels, usage: _Usage, emit) -> list[str]:
    total = len(parts)
    done = 0
    results: list[str] = [""] * total
    sem = asyncio.Semaphore(MAP_CONCURRENCY)
    await emit("progress", {"stage": "map", "done": 0, "total": total,
                            "message": tr("Đang đọc phần 1/{total}…", total=total)})

    async def one(i: int, part: list[SourceRef]) -> None:
        nonlocal done
        async with sem:
            msg = _source_turn(part, labels, map_prompt(req.task, i + 1, total, req.topic, req.lang))
            results[i] = await _call(req, [ChatMessage("user", msg)], usage, MAP_OUTPUT_TOKENS, light=True)
        done += 1
        await emit("progress", {"stage": "map", "done": done, "total": total,
                                "message": tr("Đã đọc {done}/{total} phần", done=done, total=total)})

    try:
        async with asyncio.TaskGroup() as tg:
            for i, part in enumerate(parts):
                tg.create_task(one(i, part))
    except* StudioError as group:
        # Một phần lỗi -> TaskGroup huỷ các phần còn lại; báo lỗi đầu tiên (giữ mã lỗi gốc).
        raise group.exceptions[0] from None
    return results


async def _reduce(req: StudioRequest, notes: list[str], usage: _Usage, emit, budget: int, on_token) -> str:
    """Gộp ghi chú; nếu quá dài thì gộp từng nhóm trước (nhiều tầng)."""
    level = 1
    while sum(estimate_tokens(n) for n in notes) > budget * REDUCE_BUDGET_SHARE and len(notes) > 1:
        groups: list[list[str]] = []
        current: list[str] = []
        used = 0
        for n in notes:
            t = estimate_tokens(n)
            if current and used + t > budget * REDUCE_BUDGET_SHARE:
                groups.append(current)
                current, used = [], 0
            current.append(n)
            used += t
        if current:
            groups.append(current)
        if len(groups) == len(notes):  # mỗi ghi chú đã quá dài: không gộp nhỏ hơn được nữa
            break
        await emit("progress", {"stage": "reduce", "done": 0, "total": len(groups),
                                "message": tr("Đang gộp ghi chú (tầng {level})…", level=level)})
        merged = []
        for g in groups:
            instr = merge_prompt(req.task, req.lang)
            merged.append(await _call(req, [ChatMessage("user", _notes_turn(g, instr))], usage, MAP_OUTPUT_TOKENS,
                                      light=True))
        notes = merged
        level += 1
    await emit("progress", {"stage": "write", "done": 0, "total": 1, "message": tr("Đang viết kết quả…")})
    prompt = reduce_prompt(req.task, req.topic, req.count, req.minutes, req.audio_style, req.lang, req.lang_auto,
                           length=req.length, design=req.design)
    return await _call(req, [ChatMessage("user", _notes_turn(notes, prompt))], usage, req.final_tokens, on_token)


async def design_theme(req: StudioRequest, description: str, usage: _Usage) -> dict:
    """AI chọn màu / phông cho giao diện Tuỳ chỉnh theo mô tả -> {"id": "custom", "prompt": ..., "spec": {...}}.
    AI lỗi hoặc trả lời không đọc được -> spec dự phòng theo từ khoá (bản trình bày vẫn được tạo)."""
    description = deck_design.clean_prompt(description)
    spec = None
    try:
        text = await _call(req, [ChatMessage("user", deck_design.theme_prompt(description))], usage,
                           THEME_OUTPUT_TOKENS, light=True, system=deck_design.THEME_SYSTEM)
        spec = deck_design.parse_spec(text)
    except StudioError as exc:
        log.warning("Không thiết kế được giao diện slide: %s", exc.message)
    fallback = spec is None
    if spec is None:
        spec = deck_design.fallback_spec(description)
    theme = deck_design.theme_from_spec(spec, description)
    # Lưu spec đã chuẩn hoá (màu đủ tương phản, phông an toàn) để bản xuất và bản xem trước giống nhau.
    out = {"id": CUSTOM_THEME, "prompt": description, "spec": {**spec, **_spec_of(theme)}}
    if fallback:
        out["fallback"] = True          # giao diện thay thế: giao diện báo để người dùng thử lại
    return out


async def redesign_theme(notebook_id: str, model: ModelInfo, provider: LLMProvider, level: str | None,
                         description: str, lang: str) -> dict:
    """Đổi giao diện Tuỳ chỉnh của một bản trình bày đã có (Studio → bản trình bày → Giao diện): một lần gọi AI nhỏ,
    chi phí ghi vào nhật ký như mọi lần chạy Studio."""
    req = StudioRequest(notebook_id=notebook_id, task=TASKS["presentation"], model=model, provider=provider,
                        reasoning_level=level, lang=lang)
    usage = _Usage()
    try:
        return await design_theme(req, description, usage)
    finally:
        _record_cost(req, usage)


def _spec_of(theme: deck_design.Theme) -> dict:
    return {"name": theme.name, "base": theme.base, "background": theme.bg, "surface": theme.surface,
            "title": theme.title, "text": theme.text, "muted": theme.muted, "line": theme.line,
            "accent": theme.accent, "accent2": theme.accent2, "cover_background": theme.cover_bg,
            "cover_background2": theme.cover_bg2, "cover_title": theme.cover_title, "cover_text": theme.cover_text,
            "title_font": theme.title_font, "body_font": theme.body_font,
            "corners": "rounded" if theme.rounded else "square"}


__all__ = ["TASKS", "StudioError", "StudioRequest", "design_theme", "part_budget_for", "redesign_theme", "run_studio",
           "split_parts"]
