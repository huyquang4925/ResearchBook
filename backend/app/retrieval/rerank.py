"""Xếp hạng lại (rerank) các đoạn tìm được trước khi gửi cho AI.

Tìm theo từ khoá + ý nghĩa cho ra vài chục đoạn ứng viên. Model rerank đọc CÂU HỎI cùng TỪNG đoạn (không chỉ so hai
vector) nên phân biệt được đoạn trả lời đúng câu hỏi với đoạn chỉ "cùng chủ đề". Chỉ xếp lại CANDIDATES đoạn đầu;
phần sau giữ nguyên thứ tự. Lỗi (mạng, key, hết hạn mức...) -> giữ thứ tự cũ, chat không bao giờ hỏng vì rerank.

Bộ chạy trên máy (BGE Reranker v2 M3, onnx_models.py): không cần key, chỉ dùng được sau khi cài ở Cài đặt → Bộ cài
(không bao giờ tự tải; vừa bị gỡ thì giữ thứ tự cũ).

Tắt mặc định; bật ở Cài đặt → Đọc hiểu nguồn, dùng chung key Voyage AI / Cohere / Jina AI với phần đọc hiểu. Áp
dụng cho mọi sổ tay (chỉ khi sổ tay phải tìm đoạn; sổ tay nhỏ gửi toàn bộ nguồn thì không cần). Chi phí ghi vào
nhật ký như embedding (model_id "voyage:rerank-3"...).

Giá tham khảo (12/2026): $0.02-0.05 / 1 triệu token. Mỗi câu hỏi gửi ~CANDIDATES đoạn × ~750 token ≈ 22K token
≈ $0.0005-0.0011.
"""

from __future__ import annotations

import logging
import os
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import httpx

from ..i18n import N_, tr
from . import onnx_models
from .catalog import ONNX, PROVIDERS, provider_label
from .embedding import KEY_ENV, EmbeddingError, _raise, breadcrumbs

log = logging.getLogger("researchbook.rerank")

# Số đoạn đầu được xếp lại mỗi câu hỏi. Đo 12/2026 (scripts/eval_retrieval.py, 40 câu hỏi, Voyage Rerank 3 xếp lại 30
# đoạn đầu sau khi trộn): đoạn đúng đứng đầu 25% -> 100% (câu trích nguyên văn) và 85% -> 100% (câu hỏi gọi tên
# chương / mục); trong 10 đoạn đầu, tỉ lệ đoạn đúng chương 0,53 -> 0,86.
CANDIDATES = 30
LOCAL_CANDIDATES = 12
MAX_DOC_CHARS = 6000     # cắt đoạn quá dài (đoạn của app ~700 token nên hiếm khi chạm)
TIMEOUT = 20             # giây: quá lâu thì bỏ qua rerank, dùng thứ tự cũ


@dataclass(frozen=True)
class RerankModel:
    provider: str
    model: str
    label: str
    price_per_m: float | None
    note: str = ""

    @property
    def spec(self) -> str:
        return f"{self.provider}:{self.model}"


# Giá tham khảo 12/2026 (USD / 1 triệu token).
MODELS: tuple[RerankModel, ...] = (  # note: dịch lúc trả về (choices)
    RerankModel("voyage", "rerank-3", "Voyage Rerank 3", 0.05,
                N_("Chính xác nhất của Voyage. 200 triệu token đầu miễn phí.")),
    RerankModel("voyage", "rerank-3-lite", "Voyage Rerank 3 Lite", 0.02,
                N_("Nhanh và rẻ hơn, kém hơn một chút. 200 triệu token đầu miễn phí.")),
    RerankModel("cohere", "rerank-v5.0-pro", "Cohere Rerank 5 Pro", 0.05, N_("Hỗ trợ tiếng Việt.")),
    RerankModel("cohere", "rerank-v5.0-fast", "Cohere Rerank 5 Fast", 0.02, N_("Nhanh và rẻ hơn bản Pro.")),
    RerankModel("jina", "jina-reranker-v3.5", "Jina Reranker v3.5", 0.05, N_("Đa ngôn ngữ.")),
    *(RerankModel(ONNX, m.id, m.label, 0.0, m.note) for m in onnx_models.MODELS if m.kind == "rerank"),
)


def find(spec: str | None) -> RerankModel | None:
    return next((m for m in MODELS if m.spec == spec), None)


@dataclass(frozen=True)
class Reranker:
    provider: str
    model: str
    api_key: str = field(repr=False)  # không bao giờ in key ra log
    base_url: str = ""

    @property
    def spec(self) -> str:
        return f"{self.provider}:{self.model}"

    @property
    def label(self) -> str:
        info = find(self.spec)
        return info.label if info else self.model

    @property
    def price_per_m(self) -> float | None:
        info = find(self.spec)
        return info.price_per_m if info else None

    def rank(self, query: str, docs: Sequence[str], *,
             client: httpx.Client | None = None) -> tuple[list[tuple[int, float]], int]:
        """([(chỉ số đoạn, điểm liên quan)] từ liên quan nhất, số token tính phí). Lỗi -> EmbeddingError."""
        if not docs:
            return [], 0
        docs = [d[:MAX_DOC_CHARS] for d in docs]
        own = client is None
        client = client or httpx.Client(timeout=TIMEOUT)
        try:
            pairs, tokens = getattr(self, f"_{self.provider}")(client, query, docs)
        except httpx.HTTPError as exc:
            raise EmbeddingError(tr("Không kết nối được {who} để xếp hạng lại.",
                                    who=provider_label(self.provider))) from exc
        finally:
            if own:
                client.close()
        seen = set()
        out = []
        for i, s in sorted(pairs, key=lambda p: -p[1]):
            if 0 <= i < len(docs) and i not in seen:
                seen.add(i)
                out.append((i, s))
        out += [(i, float("-inf")) for i in range(len(docs)) if i not in seen]  # hãng bỏ sót: giữ ở cuối
        return out, tokens

    # ---- từng hãng

    def _post(self, client: httpx.Client, url: str, body: dict) -> dict:
        resp = client.post(url, json=body, headers={"Authorization": f"Bearer {self.api_key}"})
        _raise(resp, provider_label(self.provider))
        try:
            return resp.json()
        except ValueError as exc:
            raise EmbeddingError(tr("{who} trả về dữ liệu không đọc được.", who=provider_label(self.provider))) from exc

    def _voyage(self, client, query, docs):
        data = self._post(client, f"{self.base_url}/rerank",
                          {"model": self.model, "query": query, "documents": list(docs), "truncation": True})
        pairs = [(int(d["index"]), float(d["relevance_score"])) for d in data.get("data") or []]
        return pairs, int((data.get("usage") or {}).get("total_tokens") or 0)

    def _cohere(self, client, query, docs):
        data = self._post(client, f"{self.base_url}/v2/rerank",
                          {"model": self.model, "query": query, "documents": list(docs), "top_n": len(docs)})
        pairs = [(int(d["index"]), float(d["relevance_score"])) for d in data.get("results") or []]
        billed = (data.get("meta") or {}).get("billed_units") or {}
        tokens = billed.get("input_tokens") or sum(len(d) for d in docs) // 4
        return pairs, int(tokens)

    def _onnx(self, client, query, docs):
        m = onnx_models.BY_ID[self.model]
        if not onnx_models.ready(m):   # vừa gỡ ở Cài đặt → Bộ cài: giữ thứ tự cũ, không tự tải lại
            raise EmbeddingError(onnx_models.unavailable_reason(m) or tr("Chưa tải mô hình về máy."))
        try:
            scores, tokens = onnx_models.rerank_scores(m, query, docs)
        except onnx_models.OnnxError as exc:
            raise EmbeddingError(tr("Không chạy được bộ xếp hạng lại trên máy.")) from exc
        return list(enumerate(scores)), tokens

    def _jina(self, client, query, docs):
        data = self._post(client, f"{self.base_url}/rerank",
                          {"model": self.model, "query": query, "documents": list(docs), "top_n": len(docs),
                           "return_documents": False})
        pairs = [(int(d["index"]), float(d["relevance_score"])) for d in data.get("results") or []]
        return pairs, int((data.get("usage") or {}).get("total_tokens") or 0)


# ------------------------------------------------------------------ chọn bộ xếp hạng lại


def _disabled() -> set[str]:
    try:
        from ..services.ai_config import load_disabled

        return load_disabled()
    except Exception:  # noqa: BLE001 - chưa có database (test / lúc khởi động)
        return set()


def availability(spec: str, env: Mapping[str, str] | None = None,
                 off: set[str] | None = None) -> tuple[Reranker | None, str | None]:
    """(bộ dùng được ngay, None) hoặc (None, lý do - tiếng Việt)."""
    from .choice import base_url

    env = os.environ if env is None else env
    info = find(spec)
    if info is None:
        return None, tr("Không có bộ xếp hạng lại này.")
    if info.provider == ONNX:   # chỉ dùng khi đã cài ở Cài đặt → Bộ cài (không bao giờ tự tải)
        m = onnx_models.BY_ID[info.model]
        if not onnx_models.ready(m):
            return None, onnx_models.unavailable_reason(m)
        return Reranker(ONNX, info.model, ""), None
    name = provider_label(info.provider)
    if info.provider in (_disabled() if off is None else off):
        return None, tr("{provider} đang được tắt tạm trong Cài đặt.", provider=name)
    key = (env.get(KEY_ENV[info.provider]) or "").strip()
    if not key:
        return None, tr("Chưa có API key của {provider}.", provider=name)
    return Reranker(info.provider, info.model, key, base_url(info.provider, env)), None


def current(env: Mapping[str, str] | None = None) -> Reranker | None:
    """Bộ xếp hạng lại đang bật (None = tắt hoặc chưa dùng được)."""
    from ..services import ai_config

    try:
        spec = ai_config.load_rerank()
    except Exception:  # noqa: BLE001 - chưa có database
        return None
    return availability(spec, env)[0] if spec else None


def choices(env: Mapping[str, str] | None = None) -> list[dict]:
    off = _disabled()
    out = []
    for m in MODELS:
        emb, why = availability(m.spec, env, off)
        # Bộ chạy trên máy chưa cài: mã mục ở Cài đặt → Bộ cài để giao diện dẫn tới đó.
        addon = onnx_models.BY_ID[m.model].addon if m.provider == ONNX and emb is None else None
        out.append({"id": m.spec, "provider": m.provider, "label": tr(m.label), "price_per_m": m.price_per_m,
                    "note": tr(m.note) if m.note else m.note, "available": emb is not None, "reason": why,
                    "addon": addon})
    return out


def make(spec: str, env: Mapping[str, str] | None = None) -> Reranker | None:
    return availability(spec, env)[0]


# ------------------------------------------------------------------ dùng khi tìm đoạn


def documents(conn: sqlite3.Connection, chunk_ids: Sequence[int]) -> dict[int, str]:
    """Nội dung gửi đi để xếp hạng: đường dẫn tiêu đề ("Nguồn — tên riêng › Chương") + nội dung đoạn."""
    if not chunk_ids:
        return {}
    marks = ",".join("?" for _ in chunk_ids)
    rows = conn.execute(
        f"SELECT c.id, c.source_id, c.heading, c.content, s.title FROM chunks c JOIN sources s ON s.id = c.source_id"
        f" WHERE c.id IN ({marks})", list(chunk_ids)).fetchall()
    crumbs = breadcrumbs(conn, rows)
    return {r["id"]: f"{crumb}\n\n{r['content']}" if crumb else r["content"] for r, crumb in zip(rows, crumbs)}


def apply(conn: sqlite3.Connection, reranker: Reranker, query: str, hits: list, notebook_id: str | None) -> list | None:
    """Xếp lại CANDIDATES kết quả đầu (Hit) theo bộ xếp hạng lại. None = không xếp được (giữ thứ tự cũ).

    Điểm mới của đoạn được xếp lại = 1 + điểm liên quan (luôn đứng trên phần còn lại, vốn có điểm RRF < 1)."""
    from ..services import budget
    from .base import Hit

    head = hits[:LOCAL_CANDIDATES if reranker.provider == ONNX else CANDIDATES]
    if len(head) < 2 or not query.strip():
        return None
    try:
        # Bộ chạy trên máy không tốn tiền nên vẫn chạy khi đã hết hạn mức chi tiêu.
        if reranker.provider != ONNX and budget.status(conn).blocked:
            return None
    except Exception:  # noqa: BLE001
        pass
    texts = documents(conn, [h.chunk_id for h in head])
    head = [h for h in head if h.chunk_id in texts]
    try:
        ranked, tokens = reranker.rank(query, [texts[h.chunk_id] for h in head])
    except EmbeddingError as exc:
        log.warning("Không xếp hạng lại được, giữ thứ tự cũ: %s", exc.message)
        return None
    price = reranker.price_per_m
    if reranker.provider != ONNX:
        try:
            budget.record("embedding", notebook_id=notebook_id, model_id=reranker.spec, provider=reranker.provider,
                          usage={"input_tokens": tokens, "output_tokens": 0,
                                 "cost_usd": round(tokens * price / 1e6, 8) if price is not None else None})
        except Exception:  # noqa: BLE001 - ghi nhật ký chi phí không được làm hỏng tìm kiếm
            log.debug("Không ghi được chi phí rerank", exc_info=True)
    out = []
    for i, s in ranked:
        h = head[i]
        rel = max(0.0, s) if s != float("-inf") else 0.0
        out.append(Hit(h.chunk_id, round(1.0 + rel, 4), {**(h.details or {}), "rerank": round(rel, 4),
                                                         "fused": h.score}))
    done = {h.chunk_id for h in out}
    return out + [h for h in hits if h.chunk_id not in done]


__all__ = ["CANDIDATES", "MODELS", "PROVIDERS", "RerankModel", "Reranker", "apply", "availability", "choices",
           "current", "documents", "find", "make"]
