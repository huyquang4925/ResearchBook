import os
import sys
import tempfile
import time
from pathlib import Path

import pytest

# Dùng thư mục dữ liệu tạm cho test, phải đặt TRƯỚC khi import app.
_TMP = tempfile.mkdtemp(prefix="researchbook-test-")
os.environ["DATA_DIR"] = _TMP
os.environ["MAX_UPLOAD_MB"] = "1"  # giới hạn nhỏ để test lỗi dung lượng
os.environ["MAX_FILES_PER_UPLOAD"] = "3"
# Test KHÔNG BAO GIỜ gọi API thật (kể cả khi backend/.env có key): đặt rỗng trước khi app đọc
# .env (python-dotenv không ghi đè biến đã có), tắt embedding/OCR/ngân sách mặc định.
for _k in ("GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY",
           "GROQ_API_KEY", "GITHUB_TOKEN", "XAI_API_KEY", "OPENROUTER_API_KEY",
           "CEREBRAS_API_KEY", "NVIDIA_API_KEY", "TOGETHER_API_KEY",
           "VOYAGE_API_KEY", "COHERE_API_KEY", "JINA_API_KEY"):
    os.environ[_k] = ""
os.environ["EMBEDDING_PROVIDER"] = "off"
os.environ["RESEARCHBOOK_NO_CLEANUP"] = "1"
os.environ["RESEARCHBOOK_REMOTE_BIND"] = "127.0.0.1"  # cổng cho điện thoại khi test: không mở ra mạng (tường lửa)
# Thư mục mô hình đọc hiểu do test chỉ định: app không bao giờ xoá / ghi vào thư mục mô hình thật của máy.
os.environ["ONNX_MODELS_DIR"] = os.path.join(_TMP, "onnx-models")
os.environ.setdefault("LOCAL_EMBED_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                                      ".models", "multilingual-e5-small"))  # không dọn rác "sau cập nhật" trên môi trường thật khi chạy test
# Key lưu từ trang Cài đặt ghi vào file .env tạm (KHÔNG BAO GIỜ đụng backend/.env thật).
os.environ["ENV_FILE"] = os.path.join(_TMP, "test.env")
os.environ["OCR"] = "auto"
os.environ["BUDGET_DAILY_USD"] = "0"
os.environ["BUDGET_MONTHLY_USD"] = "0"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture()
def client():
    # base_url = địa chỉ thật của app: middleware bảo mật chỉ nhận Host là 127.0.0.1/localhost.
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:  # "with" để chạy lifespan
        yield c


@pytest.fixture()
def notebook(client):
    nb = client.post("/api/notebooks", json={"title": "Test"}).json()
    yield nb
    client.delete(f"/api/notebooks/{nb['id']}")


def wait_for_source(client, source_id: str, timeout: float = 20) -> dict:
    """Chờ nguồn xử lý xong (ready/error) và trả về thông tin nguồn."""
    from app.services import ingestion

    deadline = time.time() + timeout
    while time.time() < deadline:
        src = client.get(f"/api/sources/{source_id}").json()
        if src["status"] in ("ready", "error") and not ingestion.is_active(source_id):
            return src
        time.sleep(0.05)
    raise AssertionError(f"Nguồn {source_id} không xử lý xong sau {timeout}s: {src}")
