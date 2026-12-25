"""Tải trang web và lấy nội dung chính (bỏ menu, quảng cáo, chân trang) bằng trafilatura.

- Hỗ trợ HTML, text/plain và cả PDF qua URL (giữ số trang).
- Giới hạn dung lượng tải về, thời gian chờ và số lần chuyển hướng.
- Chặn địa chỉ nội bộ của chính máy (localhost, 169.254.x.x...) để một URL
  không thể dùng để đọc dịch vụ nội bộ.
"""

from __future__ import annotations

import ipaddress
import logging
import os
import re
import urllib.request
import socket
import time
import warnings
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx

from ..config import MB, settings
from ..i18n import tr
from .base import ExtractedDoc, IngestError, clean_text, has_meaningful_text

log = logging.getLogger(__name__)
logging.getLogger("trafilatura").setLevel(logging.ERROR)
# Khi được import, trafilatura thử bật proxy SOCKS; thiếu gói PySocks thì urllib3 in
# một DependencyWarning vô hại. ResearchBook tự tải trang bằng httpx, không dùng
# bộ tải / proxy của trafilatura -> tắt riêng cảnh báo này.
warnings.filterwarnings("ignore", message="SOCKS support in urllib3", module="urllib3")

MAX_REDIRECTS = 5
MAX_URL_LENGTH = 2048
# Tự giới thiệu trung thực là một công cụ đọc trang; không giả làm trình duyệt.
# Trang nào chặn công cụ tự động thì người dùng dùng "Dán văn bản" thay thế.
USER_AGENT = "ResearchBook/0.1 (personal research notebook; single-page fetch)"
_HAS_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")


@dataclass
class FetchResult:
    url: str
    body: bytes
    content_type: str
    charset: str | None


# ------------------------------------------------------------- kiểm tra URL


def normalize_url(raw: str) -> str:
    url = (raw or "").strip()
    if not url:
        raise IngestError(tr("Hãy nhập địa chỉ trang web."))
    if len(url) > MAX_URL_LENGTH:
        raise IngestError(tr("Địa chỉ web quá dài."))
    if not _HAS_SCHEME.match(url):
        url = "https://" + url
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https"):
        raise IngestError(tr("Chỉ hỗ trợ địa chỉ bắt đầu bằng http:// hoặc https://"))
    if not parts.hostname or " " in parts.netloc:
        raise IngestError(tr("Địa chỉ web không hợp lệ."))
    return url


def resolve_host(host: str) -> list[str]:
    """Phân giải tên miền ra danh sách IP (tách riêng để test có thể thay thế)."""
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise IngestError(
            tr("Không tìm thấy tên miền \"{host}\". Kiểm tra lại địa chỉ hoặc kết nối mạng.", host=host)
        ) from exc
    return sorted({info[4][0] for info in infos})


def _ip(ip_text: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    ip = ipaddress.ip_address(ip_text.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip


def _is_forbidden(ip_text: str) -> bool:
    ip = _ip(ip_text)
    return ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast or ip.is_reserved


def _is_non_public(ip_text: str) -> bool:
    return _is_forbidden(ip_text) or not _ip(ip_text).is_global


def allowed_hosts() -> set[str]:
    return {h.strip().lower() for h in os.environ.get("URL_ALLOW_HOSTS", "").split(",") if h.strip()}


def _host_exempt(url: str) -> bool:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    port = parts.port or (443 if parts.scheme.lower() == "https" else 80)
    allow = allowed_hosts()
    return host in allow or f"{host}:{port}" in allow


def _blocked(ip_text: str, url: str) -> str | None:
    if _is_forbidden(ip_text):
        return tr("Không thể thêm địa chỉ nội bộ của máy này (localhost, 127.x, 169.254.x...).")
    if _is_non_public(ip_text) and not _host_exempt(url):
        host = urlsplit(url).hostname or ""
        return tr("Không thể thêm địa chỉ trong mạng nội bộ ({host}). Nếu đây là máy chủ tài liệu nội bộ tin cậy, "
                  "thêm {host} vào URL_ALLOW_HOSTS trong tệp cấu hình.", host=host)
    return None


def check_url_allowed(url: str) -> None:
    host = urlsplit(url).hostname or ""
    if host.lower() in ("localhost", "localhost.localdomain") or host.lower().endswith(".localhost"):
        raise IngestError(tr("Không thể thêm địa chỉ nội bộ của máy này (localhost)."))
    for ip in resolve_host(host):
        message = _blocked(ip, url)
        if message:
            raise IngestError(message)


def _connected_ip(resp: httpx.Response) -> str | None:
    stream = resp.extensions.get("network_stream")
    addr = stream.get_extra_info("server_addr") if stream is not None else None
    return str(addr[0]) if addr else None


def _check_connected(resp: httpx.Response, url: str) -> None:
    if urllib.request.getproxies():
        return
    ip = _connected_ip(resp)
    if ip and _blocked(ip, url):
        raise IngestError(tr("Trang web trỏ tới địa chỉ nội bộ khi kết nối nên đã bị chặn."))


# ------------------------------------------------------------- tải trang


def make_client() -> httpx.Client:
    return httpx.Client(
        follow_redirects=False,  # tự xử lý để kiểm tra từng địa chỉ chuyển hướng
        timeout=httpx.Timeout(settings.url_timeout, connect=min(10, settings.url_timeout)),
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/pdf,text/plain;q=0.9,*/*;q=0.5",
            "Accept-Language": "vi,en;q=0.8",
        },
    )


def _http_error_message(code: int) -> str:
    if code in (401, 403):
        return tr(
            "Trang yêu cầu đăng nhập hoặc không cho công cụ tự động tải (mã {code}). "
            "Bạn có thể mở trang, sao chép nội dung và dùng \"Dán văn bản\".", code=code
        )
    if code == 404:
        return tr("Không tìm thấy trang (lỗi 404). Kiểm tra lại địa chỉ.")
    if code == 410:
        return tr("Trang đã bị gỡ (lỗi 410).")
    if code == 429:
        return tr("Trang đang giới hạn số lần truy cập (lỗi 429). Hãy thử lại sau.")
    if code >= 500:
        return tr("Máy chủ của trang web đang gặp lỗi (mã {code}). Hãy thử lại sau.", code=code)
    return tr("Trang trả về lỗi {code}.", code=code)


def fetch(url: str) -> FetchResult:
    max_bytes = settings.url_max_mb * MB
    too_big = tr("Trang web quá lớn (vượt quá {size} MB).", size=settings.url_max_mb)
    deadline = time.monotonic() + settings.url_timeout * 2
    try:
        with make_client() as client:
            for _ in range(MAX_REDIRECTS + 1):
                check_url_allowed(url)
                with client.stream("GET", url) as resp:
                    _check_connected(resp, url)
                    if resp.is_redirect:
                        location = resp.headers.get("location")
                        if not location:
                            raise IngestError(tr("Trang chuyển hướng nhưng không cho địa chỉ mới."))
                        url = normalize_url(urljoin(url, location))
                        continue
                    if resp.status_code >= 400:
                        raise IngestError(_http_error_message(resp.status_code))
                    length = resp.headers.get("content-length", "")
                    if length.isdigit() and int(length) > max_bytes:
                        raise IngestError(too_big)
                    buf = bytearray()
                    for part in resp.iter_bytes():
                        buf.extend(part)
                        if len(buf) > max_bytes:
                            raise IngestError(too_big)
                        if time.monotonic() > deadline:
                            raise IngestError(tr("Tải trang quá lâu, đã dừng. Hãy thử lại sau."))
                    return FetchResult(
                        url=str(resp.url),
                        body=bytes(buf),
                        content_type=resp.headers.get("content-type", ""),
                        charset=resp.charset_encoding,
                    )
            raise IngestError(tr("Trang chuyển hướng quá nhiều lần."))
    except httpx.TimeoutException as exc:
        raise IngestError(
            tr("Hết thời gian chờ khi tải trang ({seconds} giây). Hãy thử lại sau.", seconds=settings.url_timeout)
        ) from exc
    except httpx.HTTPError as exc:
        raise IngestError(tr("Không tải được trang web: {error}.", error=exc.__class__.__name__)) from exc


# ------------------------------------------------------------- trích nội dung


def _looks_like_html(body: bytes) -> bool:
    head = body[:2048].lstrip().lower()
    return head.startswith((b"<!doctype html", b"<html", b"<?xml")) or b"<body" in head or b"<head" in head


def _decode_html(body: bytes, charset: str | None) -> str | bytes:
    if charset:
        try:
            return body.decode(charset, errors="replace")
        except LookupError:
            pass
    return body  # trafilatura tự đoán bảng mã (thẻ <meta charset>...)


def extract_html(html: str | bytes, url: str | None = None) -> ExtractedDoc:
    import trafilatura

    options = dict(
        url=url,
        output_format="txt",
        include_formatting=True,  # giữ "#" tiêu đề để chia đoạn theo mục
        include_comments=False,
        include_tables=True,
        include_links=False,
        include_images=False,
        # Không bật deduplicate: bộ nhớ của nó dùng chung cho cả tiến trình, đoạn lặp ở nhiều trang sẽ bị xoá.
    )
    text = trafilatura.extract(html, **options)
    if not text or not has_meaningful_text(text, 50):
        # Trang ngắn/lạ: nới lỏng bộ lọc.
        text = trafilatura.extract(html, favor_recall=True, **options) or text
    text = clean_text(text or "")
    if not has_meaningful_text(text):
        raise IngestError(tr(
            "Không lấy được nội dung chính của trang. Trang có thể cần JavaScript, "
            "yêu cầu đăng nhập, hoặc gần như không có chữ. Bạn có thể sao chép nội dung "
            "và dùng \"Dán văn bản\"."
        ))
    title = None
    try:
        meta = trafilatura.extract_metadata(html, default_url=url)
        if meta is not None and meta.title:
            title = clean_text(meta.title)[:200]
    except Exception:
        log.debug("Không đọc được metadata trang %s", url, exc_info=True)
    return ExtractedDoc(text=text, title=title, meta={"final_url": url})


def extract_url(raw_url: str) -> ExtractedDoc:
    url = normalize_url(raw_url)
    from .youtube import extract_youtube, video_id

    if video_id(url):
        return extract_youtube(url)
    result = fetch(url)
    ctype = result.content_type.split(";", 1)[0].strip().lower()
    body = result.body
    if not body:
        raise IngestError(tr("Trang web không trả về nội dung."))

    if ctype == "application/pdf" or body[:5] == b"%PDF-":
        from .pdf import extract_pdf

        doc = extract_pdf(body)
    elif ctype in ("text/html", "application/xhtml+xml") or _looks_like_html(body):
        doc = extract_html(_decode_html(body, result.charset), result.url)
    elif ctype.startswith("text/") or ctype in ("application/json", "application/xml"):
        from .text import extract_text_bytes

        doc = extract_text_bytes(body)
    else:
        raise IngestError(tr("Không hỗ trợ loại nội dung \"{type}\" từ địa chỉ này.", type=ctype or tr("không rõ")))

    doc.meta["final_url"] = result.url
    if not doc.title:
        parts = urlsplit(result.url)
        doc.title = (parts.hostname or "") + (parts.path if parts.path not in ("", "/") else "")
    return doc
