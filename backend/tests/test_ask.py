from __future__ import annotations

import json

import pytest
from test_chat import FakeProvider, default_script, parse_sse
from test_global_search import _notebook

from app.chat.ask import AskSource, map_ask_citations, parse_queries
from app.main import app
from app.providers.base import StreamEvent, Usage
from app.providers.registry import ModelRegistry, get_registry


class ScriptedProvider(FakeProvider):
    def __init__(self, scripts):
        super().__init__(script=[])
        self.scripts = list(scripts)

    def stream_chat(self, messages, system, model, reasoning_level=None, *, max_output_tokens=None):
        self.script = self.scripts.pop(0) if self.scripts else default_script()
        return super().stream_chat(messages, system, model, reasoning_level, max_output_tokens=max_output_tokens)


def _tokens(text: str) -> list:
    return [StreamEvent.token(text), StreamEvent.make_usage(Usage(input_tokens=500, output_tokens=30), "stop")]


@pytest.fixture()
def ask_provider(client, tmp_path):
    models = tmp_path / "models.json"
    models.write_text(json.dumps({"models": [
        {"provider": "fake", "model": "fake-1", "label": "Fake 1", "context_window": 200000,
         "max_output_tokens": 4096},
    ]}), encoding="utf-8")
    provider = ScriptedProvider([])
    app.dependency_overrides[get_registry] = lambda: ModelRegistry({"fake": provider}, models)
    yield provider
    app.dependency_overrides.pop(get_registry, None)


def _ask(client, **body):
    r = client.post("/api/ask", json=body)
    return r, parse_sse(r.text) if r.status_code == 200 else []


def test_parse_queries_keeps_question_first_and_cleans_lines():
    raw = "1. trận Bạch Đằng năm 938\n- \"Ngô Quyền\"\nNgô Quyền\n\nCác câu tìm:\n• Bach Dang battle\nthừa"
    assert parse_queries(raw, "Ai thắng ở Bạch Đằng?") == [
        "Ai thắng ở Bạch Đằng?", "trận Bạch Đằng năm 938", "Ngô Quyền", "Bach Dang battle"]
    assert parse_queries(None, "Câu hỏi") == ["Câu hỏi"]
    assert parse_queries("x" * 500, "Q") == ["Q"]


def test_ask_answers_from_several_notebooks_with_citations(client, ask_provider):
    a, sa = _notebook(client, "Sử Việt", "Năm 938 Ngô Quyền đánh tan quân Nam Hán trên sông Bạch Đằng.")
    b, sb = _notebook(client, "Địa lý", "Sông Bạch Đằng chảy qua Quảng Ninh và Hải Phòng ra vịnh Bắc Bộ.")
    try:
        ask_provider.scripts = [
            _tokens("sông Bạch Đằng\nNgô Quyền 938"),
            _tokens("Ngô Quyền thắng năm 938 [1]; sông chảy qua Quảng Ninh [2]. Năm [99]."),
        ]
        r, events = _ask(client, question="Sông Bạch Đằng gắn với sự kiện nào?")
        assert r.status_code == 200
        names = [e for e, _ in events]
        assert names[0] == "start" and names[-1] == "done"
        data = dict(events)
        assert data["plan"]["queries"] == ["Sông Bạch Đằng gắn với sự kiện nào?", "sông Bạch Đằng", "Ngô Quyền 938"]
        found = data["sources"]["sources"]
        assert {s["notebook_id"] for s in found} >= {a, b}
        assert data["sources"]["notebooks_searched"] >= 2
        assert [s["n"] for s in found] == list(range(1, len(found) + 1))
        cites = data["citations"]["citations"]
        assert [c["n"] for c in cites] == [1, 2]
        assert all(c["notebook_title"] and c["chunk_id"] for c in cites)
        assert data["citations"]["invalid"] == [99]

        plan_call, answer_call = ask_provider.calls[-2:]
        assert "<notebooks>" in plan_call["messages"][0].text and "Sử Việt" in plan_call["messages"][0].text
        prompt = answer_call["messages"][0].text
        assert 'notebook="Sử Việt"' in prompt and 'notebook="Địa lý"' in prompt
        assert prompt.index("<sources>") < prompt.index("<question>") and "Hôm nay là" in prompt
        assert "<source " in prompt and "tiếng Việt" in prompt
    finally:
        client.delete(f"/api/notebooks/{a}")
        client.delete(f"/api/notebooks/{b}")


def test_ask_skips_locked_notebooks(client, ask_provider):
    locked = client.post("/api/notebooks", json={"title": "Bí mật", "password": "matkhau123"}).json()["id"]
    a, _ = _notebook(client, "Công khai", "Thăng Long được Lý Thái Tổ chọn làm kinh đô năm 1010.")
    try:
        ask_provider.scripts = [_tokens("Thăng Long"), _tokens("Năm 1010 [1].")]
        _, events = _ask(client, question="Thăng Long thành kinh đô năm nào?")
        data = dict(events)
        assert data["sources"]["locked_skipped"] >= 1
        assert all(s["notebook_id"] != locked for s in data["sources"]["sources"])
        plan_text = ask_provider.calls[-2]["messages"][0].text
        assert "Bí mật" not in plan_text
    finally:
        client.delete(f"/api/notebooks/{a}")
        client.delete(f"/api/notebooks/{locked}")


def test_ask_without_matches_does_not_call_answer_model(client, ask_provider):
    ask_provider.scripts = [_tokens("zzqxv")]
    before = len(ask_provider.calls)
    _, events = _ask(client, question="zzqxvwk")
    data = dict(events)
    if data["sources"]["sources"]:
        pytest.skip("có notebook khác trong DB test khớp câu hỏi")
    assert data["done"] == {"status": "no_sources"}
    assert len(ask_provider.calls) == before + 1


def test_ask_empty_and_provider_errors(client, ask_provider):
    a, _ = _notebook(client, "Hoá", "Nước sôi ở 100 độ C ở áp suất tiêu chuẩn.")
    try:
        ask_provider.scripts = [_tokens("nước sôi"), _tokens("   ")]
        _, events = _ask(client, question="Nước sôi ở bao nhiêu độ?")
        err = dict(events)["error"]
        assert err["code"] == "empty" and err["retry_with_other_model"] is True

        from app.providers.errors import ProviderError
        ask_provider.scripts = [_tokens("nước sôi"),
                                [StreamEvent.make_error(ProviderError("overloaded", "Quá tải", "Fake AI"))]]
        _, events = _ask(client, question="Nước sôi ở bao nhiêu độ?")
        assert dict(events)["error"]["code"] == "overloaded"
    finally:
        client.delete(f"/api/notebooks/{a}")


def test_ask_validation(client, ask_provider):
    assert client.post("/api/ask", json={"question": "  "}).status_code == 422
    assert client.post("/api/ask", json={"question": "x", "extra": 1}).status_code == 422
    assert client.post("/api/ask", json={"question": "x", "model": "nope:none"}).status_code == 404


def test_map_ask_citations_ignores_value_ranges():
    src = AskSource(n=1, notebook_id="n", notebook_title="N", notebook_emoji=None, chunk_id=1, source_id="s",
                    source_title="S", source_type="text", source_url=None, page=None, page_end=None,
                    page_label=None, heading=None, char_start=0, char_end=3, content="abc", tokens=1)
    cites, invalid = map_ask_citations("Tuổi trong khoảng [18, 60] theo [1].", [src])
    assert [c["n"] for c in cites] == [1] and invalid == []


def test_ask_works_when_model_has_no_context_or_output_limit(client, tmp_path):
    """Model tự thêm có thể để trống context_window và max_output_tokens: vẫn trả lời, như chat thường."""
    models = tmp_path / "models.json"
    models.write_text(json.dumps({"models": [{"provider": "fake", "model": "fake-1", "label": "Fake 1"}]}),
                      encoding="utf-8")
    provider = ScriptedProvider([_tokens("nước sôi"), _tokens("Nước sôi ở 100 độ C [1].")])
    registry = ModelRegistry({"fake": provider}, models)
    model, _ = registry.resolve("fake:fake-1")
    assert model.context_window is None and model.max_output_tokens is None
    app.dependency_overrides[get_registry] = lambda: registry
    a, _ = _notebook(client, "Vật lý", "Nước sôi ở 100 độ C tại áp suất tiêu chuẩn.")
    try:
        _, events = _ask(client, question="Nước sôi ở bao nhiêu độ?")
        data = dict(events)
        assert "error" not in data
        assert data["done"]["status"] == "done"
        assert [c["n"] for c in data["citations"]["citations"]] == [1]
    finally:
        client.delete(f"/api/notebooks/{a}")
        app.dependency_overrides.pop(get_registry, None)
