"""Xếp hạng lại (rerank): hình dạng request từng hãng, xếp lại kết quả tìm kiếm, lỗi thì giữ thứ tự cũ, cài đặt."""

from __future__ import annotations

import json

import httpx
import pytest
from test_retrieval import insert_source

from app.db import connect
from app.retrieval import rerank, retrieve
from app.retrieval.base import Hit
from app.retrieval.embedding import EmbeddingError
from app.retrieval.lexical import LexicalRetriever
from app.routers import embedding_settings
from app.services import ai_config, budget


def _call(ranker, handler, query="Thu nhập vùng núi?", docs=("Đoạn A", "Đoạn B", "Đoạn C")):
    seen: dict = {}

    def wrapped(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return handler(seen["body"])

    with httpx.Client(transport=httpx.MockTransport(wrapped)) as c:
        out = ranker.rank(query, list(docs), client=c)
    return seen, out


def test_voyage_request_shape_and_order():
    ranker = rerank.Reranker("voyage", "rerank-3", "pa-KEY", "https://voyage.test/v1")
    seen, (pairs, tokens) = _call(ranker, lambda b: httpx.Response(200, json={
        "data": [{"index": 2, "relevance_score": 0.9}, {"index": 0, "relevance_score": 0.4},
                 {"index": 1, "relevance_score": 0.1}], "usage": {"total_tokens": 77}}))
    assert seen["url"] == "https://voyage.test/v1/rerank" and seen["auth"] == "Bearer pa-KEY"
    assert seen["body"] == {"model": "rerank-3", "query": "Thu nhập vùng núi?",
                            "documents": ["Đoạn A", "Đoạn B", "Đoạn C"], "truncation": True}
    assert [i for i, _ in pairs] == [2, 0, 1] and tokens == 77
    assert "pa-KEY" not in repr(ranker)


def test_cohere_and_jina_request_shapes():
    def results(b):
        # Trả lộn thứ tự + bỏ sót một đoạn: app tự xếp theo điểm, đoạn bị sót đứng cuối.
        return httpx.Response(200, json={"results": [{"index": 0, "relevance_score": 0.2},
                                                     {"index": 1, "relevance_score": 0.8}],
                                         "meta": {"billed_units": {"input_tokens": 50}},
                                         "usage": {"total_tokens": 60}})

    seen, (pairs, tokens) = _call(rerank.Reranker("cohere", "rerank-v5.0-pro", "co-KEY", "https://co.test"), results)
    assert seen["url"] == "https://co.test/v2/rerank" and seen["body"]["top_n"] == 3
    assert [i for i, _ in pairs] == [1, 0, 2] and tokens == 50
    seen, (pairs, tokens) = _call(rerank.Reranker("jina", "jina-reranker-v3.5", "jina-KEY", "https://jina.test/v1"),
                                  results)
    assert seen["url"] == "https://jina.test/v1/rerank" and seen["body"]["return_documents"] is False
    assert [i for i, _ in pairs] == [1, 0, 2] and tokens == 60


def test_http_errors_become_embedding_errors():
    ranker = rerank.Reranker("voyage", "rerank-3", "bad", "https://voyage.test/v1")
    with pytest.raises(EmbeddingError) as exc:
        _call(ranker, lambda b: httpx.Response(401, json={"detail": "invalid key"}))
    assert exc.value.auth and "bad" not in exc.value.message


class FakeRanker(rerank.Reranker):
    """Đảo ngược thứ tự ứng viên (hoặc báo lỗi)."""

    calls: list = []
    fail = False

    def rank(self, query, docs, *, client=None):
        FakeRanker.calls.append((query, list(docs)))
        if FakeRanker.fail:
            raise EmbeddingError("Voyage AI đang quá tải.", status=503)
        n = len(docs)
        return [(i, 1.0 - k / n) for k, i in enumerate(reversed(range(n)))], 100 * n


@pytest.fixture()
def report(client):
    nid = client.post("/api/notebooks", json={"title": "Xếp hạng"}).json()["id"]
    conn = connect()
    text = "\n\n".join(f"# Mục {i}\n\n" + f"Mục {i} bàn về chi phí vận chuyển nông sản ở vùng {i}. " * 40
                       for i in range(1, 9))
    insert_source(conn, nid, "Báo cáo", text)
    FakeRanker.calls, FakeRanker.fail = [], False
    yield conn, nid
    conn.close()
    client.delete(f"/api/notebooks/{nid}")
    c = connect()
    with c:
        c.execute("DELETE FROM usage_log WHERE notebook_id = ?", (nid,))
    c.close()


def test_retrieve_reorders_candidates_and_logs_cost(report):
    conn, nid = report
    kw = dict(mode="search", top_k=4, retrievers=[LexicalRetriever()], focus_tokens=0)
    base = retrieve(conn, nid, "chi phí vận chuyển nông sản", reranker=False, **kw)
    ranked = retrieve(conn, nid, "chi phí vận chuyển nông sản",
                      reranker=FakeRanker("voyage", "rerank-3", "k", "https://x"), **kw)
    query, docs = FakeRanker.calls[0]
    assert query == "chi phí vận chuyển nông sản" and len(docs) >= 4
    assert docs[0].startswith("Báo cáo › Mục ")  # gửi kèm đường dẫn tiêu đề của đoạn
    assert [c.chunk_id for c in ranked.chunks] != [c.chunk_id for c in base.chunks]
    assert all(c.score >= 1.0 for c in ranked.chunks)  # đoạn đã xếp lại luôn đứng trên phần còn lại
    assert "rerank" in ranked.retrievers and "Đã xếp hạng lại bằng Voyage Rerank 3" in ranked.reason
    row = conn.execute("SELECT kind, model_id, provider, input_tokens, cost_usd FROM usage_log"
                       " WHERE notebook_id = ? AND model_id = 'voyage:rerank-3'", (nid,)).fetchone()
    assert tuple(row) == ("embedding", "voyage:rerank-3", "voyage", 100 * len(docs),
                          pytest.approx(100 * len(docs) * 0.05 / 1e6))


def test_rerank_failure_keeps_original_order(report):
    conn, nid = report
    FakeRanker.fail = True
    kw = dict(mode="search", top_k=4, retrievers=[LexicalRetriever()], focus_tokens=0)
    base = retrieve(conn, nid, "chi phí vận chuyển", reranker=False, **kw)
    failed = retrieve(conn, nid, "chi phí vận chuyển", reranker=FakeRanker("voyage", "rerank-3", "k", "https://x"),
                      **kw)
    assert [c.chunk_id for c in failed.chunks] == [c.chunk_id for c in base.chunks]
    assert "rerank" not in failed.retrievers and "xếp hạng lại" not in failed.reason


@pytest.mark.parametrize(("provider", "model", "called"), [
    ("onnx", "bge-reranker-v2-m3", True),   # chạy trên máy, không tốn tiền
    ("voyage", "rerank-3", False),
])
def test_spending_limit_only_stops_paid_rerankers(monkeypatch, report, provider, model, called):
    conn, nid = report
    over = budget.BudgetStatus(today_usd=2, month_usd=2, daily_limit=1, monthly_limit=0, action="block")
    monkeypatch.setattr(budget, "status", lambda _conn=None: over)
    ids = [r[0] for r in conn.execute("SELECT id FROM chunks WHERE notebook_id = ? ORDER BY position", (nid,))]
    hits = [Hit(cid, 0.03 - i * 0.001) for i, cid in enumerate(ids[:3])]
    out = rerank.apply(conn, FakeRanker(provider, model, "", ""), "q", hits, nid)
    assert len(FakeRanker.calls) == called
    assert (out and [h.chunk_id for h in out]) == (ids[2::-1] if called else None)


def test_apply_keeps_tail_after_candidates(monkeypatch, report):
    conn, nid = report
    monkeypatch.setattr(rerank, "CANDIDATES", 3)
    ids = [r[0] for r in conn.execute("SELECT id FROM chunks WHERE notebook_id = ? ORDER BY position", (nid,))]
    hits = [Hit(cid, 0.03 - i * 0.001) for i, cid in enumerate(ids[:6])]
    out = rerank.apply(conn, FakeRanker("voyage", "rerank-3-lite", "k", "https://x"), "q", hits, nid)
    assert [h.chunk_id for h in out] == [ids[2], ids[1], ids[0], *ids[3:6]]
    assert out[0].details["rerank"] == 1.0 and out[3].score == hits[3].score


def test_rerank_setting_lists_choices_and_verifies(client, monkeypatch):
    monkeypatch.delenv("VOYAGE_API_KEY", raising=False)
    data = client.get("/api/settings/embedding").json()
    assert data["rerank"] is None
    voyage = next(c for c in data["rerank_choices"] if c["id"] == "voyage:rerank-3")
    assert not voyage["available"] and voyage["reason"] == "Chưa có API key của Voyage AI."
    r = client.put("/api/settings/embedding/rerank", json={"rerank": "voyage:rerank-3"}).json()
    assert r["ok"] is False and ai_config.load_rerank() is None

    monkeypatch.setenv("VOYAGE_API_KEY", "pa-FAKEFAKEFAKE")
    state = {"status": 401}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/rerank")
        if state["status"] != 200:
            return httpx.Response(state["status"], json={"detail": "nope"})
        return httpx.Response(200, json={"data": [{"index": 0, "relevance_score": 0.5}], "usage": {"total_tokens": 3}})

    monkeypatch.setattr(embedding_settings, "TRANSPORT", httpx.MockTransport(handler))
    r = client.put("/api/settings/embedding/rerank", json={"rerank": "voyage:rerank-3"}).json()
    assert r["ok"] is False and r["message"].startswith("Chưa bật được") and ai_config.load_rerank() is None
    state["status"] = 200
    try:
        r = client.put("/api/settings/embedding/rerank", json={"rerank": "voyage:rerank-3"}).json()
        assert r["ok"] and r["settings"]["rerank"] == "voyage:rerank-3"
        assert rerank.current().spec == "voyage:rerank-3"
        r = client.put("/api/settings/embedding/rerank", json={"rerank": "rác:không-có"}).json()
        assert r["ok"] is False and ai_config.load_rerank() == "voyage:rerank-3"
    finally:
        r = client.put("/api/settings/embedding/rerank", json={"rerank": None}).json()
    assert r["ok"] and ai_config.load_rerank() is None and rerank.current() is None


def test_usage_report_names_rerank(client):
    from app.services import budget

    nid = client.post("/api/notebooks", json={"title": "Chi phí rerank"}).json()["id"]
    try:
        budget.record("embedding", notebook_id=nid, model_id="voyage:rerank-3", provider="voyage",
                      usage={"input_tokens": 1000, "output_tokens": 0, "cost_usd": 0.00005})
        rows = client.get("/api/usage?days=1").json().get("by_model", [])
        found = [m for m in rows if m.get("model_id") == "voyage:rerank-3"]
        assert found and found[0]["label"] == "Voyage Rerank 3"
        assert found[0]["provider_label"] == "Voyage AI · xếp hạng lại"
    finally:
        conn = connect()
        with conn:
            conn.execute("DELETE FROM usage_log WHERE notebook_id = ?", (nid,))
        conn.close()
        client.delete(f"/api/notebooks/{nid}")
