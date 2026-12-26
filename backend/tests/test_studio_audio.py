"""Studio 1.9.2: Thẻ ghi nhớ và Tóm tắt âm thanh (Gemini TTS được giả lập, không gọi API thật)."""

from __future__ import annotations

import base64
import datetime as dt
import io
import json
import math
import struct
import zipfile

import httpx
import pytest
from test_studio import ScriptedProvider, run

from app.main import app
from app.providers.base import StreamEvent, Usage
from app.providers.gemini import GeminiProvider
from app.providers.registry import ModelRegistry, get_registry
from app.studio import audio as audio_mod

SCRIPT = ("Minh: Chào Lan, hôm nay mình kể chuyện Bạch Đằng nhé [1].\n"
          "Lan: Vâng, năm 938 Ngô Quyền thắng quân Nam Hán [1].\n"
          "**Minh:** Thật đáng nhớ!\n"
          "tiếp ý của Minh.")


class PodcastProvider(ScriptedProvider):
    async def _gen_for(self, prompt, n):
        if "KỊCH BẢN" in prompt or "BÀI ĐỌC" in prompt:
            for i in range(0, len(SCRIPT), 9):
                yield StreamEvent.token(SCRIPT[i:i + 9])
            yield StreamEvent.make_usage(Usage(input_tokens=100, output_tokens=60))
            return
        async for ev in super()._gen_for(prompt, n):
            yield ev


def pcm(seconds: float) -> bytes:
    n = int(audio_mod.SAMPLE_RATE * seconds)
    return b"".join(struct.pack("<h", int(6000 * math.sin(2 * math.pi * 330 * i / audio_mod.SAMPLE_RATE)))
                    for i in range(n))


class FakeGemini:
    """Giả lập POST /v1beta/interactions: ghi lại request, trả PCM (hoặc lỗi)."""

    def __init__(self):
        self.requests: list[dict] = []
        self.fail: int | None = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.requests.append({"url": str(request.url), "key": request.headers.get("x-goog-api-key"), "body": body})
        if self.fail:
            return httpx.Response(self.fail, json={"error": {"message": "lỗi giả"}})
        audio = base64.b64encode(pcm(0.5)).decode()
        return httpx.Response(200, json={"steps": [{"type": "model_output", "content": [
            {"type": "audio", "mime_type": "audio/l16", "data": audio}]}],
            "usage": {"total_input_tokens": 40, "total_output_tokens": 13}})


@pytest.fixture()
def studio(client, tmp_path, monkeypatch):
    models = tmp_path / "models.json"
    models.write_text(json.dumps({"models": [
        {"provider": "fake", "model": "cheap", "label": "Cheap", "cheap": True, "context_window": 1000000,
         "reasoning_levels": ["off", "low", "high"]}]}), encoding="utf-8")
    provider = PodcastProvider()
    gemini = GeminiProvider("AIzaTESTKEY000000000000000000000000000")
    app.dependency_overrides[get_registry] = lambda: ModelRegistry({"fake": provider, "gemini": gemini}, models)
    fake = FakeGemini()
    real = httpx.AsyncClient
    monkeypatch.setattr(audio_mod.httpx, "AsyncClient",
                        lambda *a, **kw: real(transport=httpx.MockTransport(fake.handler), timeout=10))
    yield provider, gemini, fake
    app.dependency_overrides.pop(get_registry, None)


@pytest.fixture()
def nb(client):
    from conftest import wait_for_source

    nid = client.post("/api/notebooks", json={"title": "Studio âm thanh"}).json()["id"]
    sid = client.post(f"/api/notebooks/{nid}/sources/text", json={
        "title": "Lịch sử", "text": "Năm 938 Ngô Quyền thắng ở Bạch Đằng. Năm 1010 Lý Thái Tổ dời đô về Thăng Long."
    }).json()["id"]
    wait_for_source(client, sid)
    yield nid
    client.delete(f"/api/notebooks/{nid}")


# ------------------------------------------------------------------ thẻ ghi nhớ


def test_flashcards_count_and_format(client, studio, nb):
    provider, _, _ = studio
    r, ev = run(client, nb, "flashcards", count=7, topic="Các mốc năm")
    assert r.status_code == 200
    prompt = provider.calls[-1]["messages"][-1].content
    assert "ĐÚNG 7 THẺ GHI NHỚ" in prompt and "**Hỏi:**" in prompt and "**Đáp:**" in prompt and "Các mốc năm" in prompt
    note = client.get(f"/api/notes/{dict(ev)['done']['note_id']}").json()
    assert note["kind"] == "flashcards" and note["title"].startswith("Thẻ ghi nhớ 7 thẻ") and note["meta"]["count"] == 7
    run(client, nb, "flashcards")
    assert "ĐÚNG 20 THẺ" in provider.calls[-1]["messages"][-1].content       # mặc định 20 thẻ
    assert run(client, nb, "flashcards", count=4)[0].status_code == 422
    assert run(client, nb, "flashcards", count=51)[0].status_code == 422


# ------------------------------------------------------------------ tóm tắt âm thanh


def test_wrapped_audio_script_keeps_saved_text_and_citations(client, studio, nb, monkeypatch):
    provider, _, fake = studio

    async def response(prompt, n):
        text = f"```markdown\n{SCRIPT}\n```" if wrapped else SCRIPT
        yield StreamEvent.token(text)
        yield StreamEvent.make_usage(Usage(input_tokens=100, output_tokens=60))

    monkeypatch.setattr(provider, "_gen_for", response)
    notes = []
    for wrapped in (False, True):
        r, events = run(client, nb, "audio", minutes=2, audio_style="dialogue")
        assert r.status_code == 200 and events[-1][0] == "done", events
        notes.append(client.get(f"/api/notes/{dict(events)['done']['note_id']}").json())

    assert notes[0]["citations"]
    assert notes[1]["content"] == notes[0]["content"] == SCRIPT
    assert notes[1]["citations"] == notes[0]["citations"]
    assert len(fake.requests) == 2
    assert fake.requests[1]["body"]["input"] == fake.requests[0]["body"]["input"]


def test_audio_summary_end_to_end(client, studio, nb):
    provider, gemini, fake = studio
    r, ev = run(client, nb, "audio", minutes=2, audio_style="dialogue", topic="Trận Bạch Đằng",
                voices={"Minh": "Charon", "Lan": "Aoede", "narrator": "Khong-co"}, tts_model="gemini-3.8-flash-lite-tts")
    assert r.status_code == 200
    names = [e for e, _ in ev]
    assert names[-1] == "done" and any(e == "progress" and d["stage"] == "audio" for e, d in ev)
    prompt = provider.calls[-1]["messages"][-1].content
    assert "KỊCH BẢN" in prompt and "khoảng 2 phút" in prompt and "300 từ" in prompt and "Trận Bạch Đằng" in prompt

    req = fake.requests[0]
    assert req["url"].endswith("/v1beta/interactions") and req["key"] == gemini.api_key
    body = req["body"]
    assert body["model"] == "gemini-3.8-flash-lite-tts"
    assert body["response_format"] == {"type": "audio", "mime_type": "audio/l16", "sample_rate": 24000}
    assert body["generation_config"]["speech_config"]["speakers"] == [
        {"speaker": "Minh", "voice": "Charon"}, {"speaker": "Lan", "voice": "Aoede"}]
    texts = [(c["annotations"][0]["speaker"], c["text"]) for c in body["input"][0]["content"]]
    assert texts == [("Minh", "Chào Lan, hôm nay mình kể chuyện Bạch Đằng nhé."),
                     ("Lan", "Vâng, năm 938 Ngô Quyền thắng quân Nam Hán."),
                     ("Minh", "Thật đáng nhớ! tiếp ý của Minh.")]                 # bỏ [số], **, nối dòng tiếp

    note = client.get(f"/api/notes/{dict(ev)['done']['note_id']}").json()
    assert note["kind"] == "audio" and note["title"].startswith("Tóm tắt âm thanh 2 phút")
    assert note["content"].startswith("Minh: Chào Lan") and note["citations"]           # kịch bản giữ trích dẫn
    meta = note["meta"]["audio"]
    assert meta["seconds"] == 0.5 and meta["bitrate_kbps"] == 64 and meta["tts_model"] == "gemini-3.8-flash-lite-tts"
    assert meta["voices"] == {"Minh": "Charon", "Lan": "Aoede"}                         # giọng lạ bị bỏ
    assert meta["tts_tokens"] == {"input": 40, "output": 13}

    mp3 = client.get(f"/api/notes/{note['id']}/audio")
    assert mp3.status_code == 200 and mp3.headers["content-type"] == "audio/mpeg" and len(mp3.content) == meta["bytes"]
    part = client.get(f"/api/notes/{note['id']}/audio", headers={"Range": "bytes=0-99"})
    assert part.status_code == 206 and len(part.content) == 100                         # tua được
    dl = client.get(f"/api/notes/{note['id']}/audio?download=true")
    assert "attachment" in dl.headers["content-disposition"] and ".mp3" in dl.headers["content-disposition"]

    usage = client.get("/api/usage").json()
    assert any("gemini-3.8-flash-lite-tts" in json.dumps(v, ensure_ascii=False) for v in usage.values())

    path = audio_mod.audio_path(nb, note["id"])
    assert path.is_file()
    client.delete(f"/api/notes/{note['id']}")
    assert not path.exists()                                                           # xoá ghi chú: xoá luôn MP3


def test_audio_needs_gemini_key(client, studio, nb):
    _, gemini, _ = studio
    gemini.api_key = ""
    r, _ = run(client, nb, "audio", minutes=5)
    assert r.status_code == 409 and "Gemini" in r.json()["detail"]
    opts = client.get("/api/studio/audio").json()
    assert opts["available"] is False and "Gemini" in opts["reason"]
    gemini.api_key = "AIzaTESTKEY000000000000000000000000000"
    opts = client.get("/api/studio/audio").json()
    assert opts["available"] and opts["lengths"] == [2, 5, 10] and {m["id"] for m in opts["models"]} == set(audio_mod.TTS_MODELS)


def test_tts_failure_keeps_script_and_can_redo(client, studio, nb):
    _, _, fake = studio
    fake.fail = 429
    r, ev = run(client, nb, "audio", minutes=2, audio_style="narration")
    assert r.status_code == 200 and [e for e, _ in ev][-1] == "done"
    note = client.get(f"/api/notes/{dict(ev)['done']['note_id']}").json()
    assert "giới hạn" in note["meta"]["audio_error"] and "audio" not in note["meta"]
    assert client.get(f"/api/notes/{note['id']}/audio").status_code == 404
    fake.fail = None
    redo = client.post(f"/api/notes/{note['id']}/audio", json={"voices": {"narrator": "Leda"}})
    assert redo.status_code == 200
    meta = redo.json()["meta"]
    assert meta["audio"]["seconds"] > 0 and "audio_error" not in meta and meta["audio"]["voices"] == {"narrator": "Leda"}
    single = fake.requests[-1]["body"]
    assert single["generation_config"]["speech_config"] == [{"voice": "Leda"}]          # một người đọc: một giọng
    assert client.get(f"/api/notes/{note['id']}/audio").status_code == 200


def test_export_import_keeps_audio(client, studio, nb):
    _, ev = run(client, nb, "audio", minutes=2)
    note_id = dict(ev)["done"]["note_id"]
    data = client.get(f"/api/notebooks/{nb}/export.zip").content
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert f"audio/{note_id}.mp3" in z.namelist()
    new_nb = client.post("/api/notebooks/import", files={"file": ("nb.zip", data, "application/zip")}).json()["notebook_id"]
    try:
        notes = [n for n in client.get(f"/api/notebooks/{new_nb}/notes").json() if n["kind"] == "audio"]
        assert notes and client.get(f"/api/notes/{notes[0]['id']}/audio").status_code == 200
    finally:
        client.delete(f"/api/notebooks/{new_nb}")


# ------------------------------------------------------------------ phần thuần


def test_script_parsing_and_batching():
    assert audio_mod.spoken("**Năm 938** [1, 2] xem https://x.vn nhé [3–4].") == "Năm 938 xem nhé."
    turns = audio_mod.parse_turns("Đoạn một [1].\n\nĐoạn **hai**.", "narration")
    assert turns == [(None, "Đoạn một."), (None, "Đoạn hai.")]
    long = [("Minh", "Câu dài. " * 400), ("Lan", "Ngắn.")]
    groups = audio_mod.batches(long, limit=500)
    assert all(sum(len(t) for _, t in g) <= 500 for g in groups) and groups[-1][-1] == ("Lan", "Ngắn.")
    assert sum(len(g) for g in groups) > 2                                              # lượt quá dài bị cắt theo câu


def test_audio_response_shapes():
    a, b = pcm(0.1), pcm(0.2)
    wav = b"RIFF" + b"\0" * 32 + b"data" + struct.pack("<I", len(a)) + a
    def resp(*chunks):
        return {"steps": [{"type": "thought"}, {"type": "model_output", "content": [
            {"type": "text", "text": "x"}, *({"type": "audio", "data": base64.b64encode(c).decode()} for c in chunks)]}]}
    assert audio_mod.audio_from_response(resp(a)) == a
    assert audio_mod.audio_from_response(resp(wav)) == a                               # bỏ phần đầu WAV
    assert audio_mod.audio_from_response(resp(a, a + b)) == a + b                     # bản cộng dồn: lấy mục cuối
    assert audio_mod.audio_from_response(resp(b, a)) == b + a                         # từng khúc: ghép lại
    with pytest.raises(audio_mod.AudioError):
        audio_mod.audio_from_response({"steps": []})


def test_tts_prices_double_from_2027():
    before = audio_mod.estimate("gemini-3.8-flash-tts", 10, dt.date(2026, 12, 17))
    after = audio_mod.estimate("gemini-3.8-flash-tts", 10, dt.date(2027, 1, 2))
    assert 0.13 < before < 0.14 and after == pytest.approx(before * 2, rel=1e-6)
    assert audio_mod.estimate("gemini-3.8-flash-lite-tts", 10, dt.date(2026, 12, 17)) < before
