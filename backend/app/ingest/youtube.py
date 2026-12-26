from __future__ import annotations

import html
import json
import logging
import re
from urllib.parse import parse_qs, urlsplit

import httpx

from ..config import settings
from ..i18n import tr
from .base import ExtractedDoc, IngestError, clean_text, has_meaningful_text

log = logging.getLogger(__name__)

WATCH_URL = "https://www.youtube.com/watch?v={id}"
PLAYER_URL = "https://www.youtube.com/youtubei/v1/player?key={key}"
INNERTUBE_CLIENT = {"clientName": "ANDROID", "clientVersion": "20.10.38"}
USER_AGENT = "ResearchBook/0.1 (personal research notebook; caption fetch)"
PREFERRED_LANGS = ("vi", "en", "fr", "es", "zh-Hans", "zh", "zh-Hant", "de")
# Regional Chinese codes name a script rather than a separate language here.
_LANG_ALIASES = {"zh-cn": "zh-Hans", "zh-tw": "zh-Hant"}
PARAGRAPH_SECONDS = 60
MAX_TRANSCRIPT_BYTES = 8 * 1024 * 1024

_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com",
          "www.youtube-nocookie.com"}
_PATH_PREFIXES = ("/shorts/", "/embed/", "/live/", "/v/", "/e/")
_API_KEY = re.compile(r'"INNERTUBE_API_KEY":\s*"([a-zA-Z0-9_-]+)"')
_CONSENT_VALUE = re.compile(r'name="v" value="(.*?)"')
_TAG = re.compile(r"<[^>]+>")


def video_id(url: str) -> str | None:
    try:
        parts = urlsplit(url if "://" in url else "https://" + url)
    except ValueError:
        return None
    host = (parts.hostname or "").lower()
    candidate = None
    if host in ("youtu.be", "www.youtu.be"):
        candidate = parts.path.lstrip("/").split("/", 1)[0]
    elif host in _HOSTS:
        if parts.path in ("/watch", "/watch/"):
            candidate = (parse_qs(parts.query).get("v") or [""])[0]
        else:
            for prefix in _PATH_PREFIXES:
                if parts.path.startswith(prefix):
                    candidate = parts.path[len(prefix):].split("/", 1)[0]
                    break
    return candidate if candidate and _ID.match(candidate) else None


def _client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(
        transport=transport,
        follow_redirects=True,
        max_redirects=5,
        timeout=httpx.Timeout(settings.url_timeout, connect=min(10, settings.url_timeout)),
        headers={"User-Agent": USER_AGENT, "Accept-Language": "vi,en;q=0.8"},
    )


def _watch_page(client: httpx.Client, vid: str) -> str:
    resp = client.get(WATCH_URL.format(id=vid))
    if resp.status_code == 429:
        raise IngestError(tr("YouTube đang giới hạn số lần truy cập (lỗi 429). Hãy thử lại sau."))
    if resp.status_code >= 400:
        raise IngestError(tr("Không mở được video YouTube (mã {code}).", code=resp.status_code))
    page = resp.text
    if 'action="https://consent.youtube.com/s"' in page:
        match = _CONSENT_VALUE.search(page)
        if match:
            client.cookies.set("CONSENT", "YES+" + match.group(1), domain=".youtube.com")
            page = client.get(WATCH_URL.format(id=vid)).text
    if 'class="g-recaptcha"' in page:
        raise IngestError(tr("YouTube đang yêu cầu xác minh chống robot cho máy này. Hãy thử lại sau."))
    return page


def _player(client: httpx.Client, vid: str, page: str) -> dict:
    match = _API_KEY.search(page)
    if not match:
        raise IngestError(tr("Không đọc được thông tin video YouTube. Hãy thử lại sau."))
    resp = client.post(PLAYER_URL.format(key=match.group(1)),
                       json={"context": {"client": INNERTUBE_CLIENT}, "videoId": vid})
    if resp.status_code >= 400:
        raise IngestError(tr("Không đọc được thông tin video YouTube (mã {code}).", code=resp.status_code))
    try:
        return resp.json()
    except ValueError as exc:
        raise IngestError(tr("Không đọc được thông tin video YouTube. Hãy thử lại sau.")) from exc


def _check_playable(data: dict) -> None:
    status = (data.get("playabilityStatus") or {}).get("status")
    if status in (None, "OK"):
        return
    if status == "LOGIN_REQUIRED":
        raise IngestError(tr("Video này cần đăng nhập (giới hạn độ tuổi hoặc riêng tư) nên không lấy được phụ đề."))
    if status == "ERROR":
        raise IngestError(tr("Video không tồn tại hoặc đã bị gỡ."))
    raise IngestError(tr("Video này không phát được ở đây nên không lấy được phụ đề."))


def _track_name(track: dict) -> str:
    name = track.get("name") or {}
    if name.get("simpleText"):
        return str(name["simpleText"])
    return "".join(str(r.get("text", "")) for r in name.get("runs") or [])


def pick_track(tracks: list[dict]) -> dict | None:
    if not tracks:
        return None

    def rank(track: dict) -> tuple[int, int, int]:
        lang = str(track.get("languageCode") or "").strip()
        auto = 1 if track.get("kind") == "asr" else 0
        # Full code first, then the part before the hyphen: `en-US` counts as
        # English and `es-419` as Spanish, instead of unknown (issue #211).
        alias = _LANG_ALIASES.get(lang.lower())
        candidates = [alias] if alias else [lang, lang.split("-", 1)[0].lower()]
        for exact, candidate in enumerate(candidates, start=1 if alias else 0):
            if candidate in PREFERRED_LANGS:
                return auto, PREFERRED_LANGS.index(candidate), exact
        return auto, len(PREFERRED_LANGS), len(candidates)

    return min(tracks, key=rank)


def _safe_caption_url(raw: str) -> str:
    url = raw.replace("&fmt=srv3", "")
    host = (urlsplit(url).hostname or "").lower()
    if urlsplit(url).scheme != "https" or not (host == "youtube.com" or host.endswith(".youtube.com")):
        raise IngestError(tr("Không đọc được phụ đề của video này."))
    return url


def parse_caption_xml(body: str) -> list[tuple[float, str]]:
    from lxml import etree

    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False, recover=True)
    try:
        root = etree.fromstring(body.encode("utf-8"), parser=parser)
    except etree.XMLSyntaxError as exc:
        raise IngestError(tr("Không đọc được phụ đề của video này.")) from exc
    if root is None:
        raise IngestError(tr("Không đọc được phụ đề của video này."))
    out: list[tuple[float, str]] = []
    for el in root.iter("text", "p"):
        raw = "".join(el.itertext())
        text = " ".join(html.unescape(_TAG.sub(" ", raw)).split())
        if not text:
            continue
        start = el.get("start")
        try:
            seconds = float(start) if start is not None else float(el.get("t") or 0) / 1000
        except ValueError:
            seconds = 0.0
        out.append((seconds, text))
    return out


def stamp(seconds: float) -> str:
    total = int(seconds)
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def to_paragraphs(lines: list[tuple[float, str]], every: int = PARAGRAPH_SECONDS) -> str:
    paragraphs: list[str] = []
    current: list[str] = []
    started: float | None = None
    for seconds, text in lines:
        if started is None:
            started = seconds
        elif seconds - started >= every and current:
            paragraphs.append(f"[{stamp(started)}] " + " ".join(current))
            current, started = [], seconds
        current.append(text)
    if current and started is not None:
        paragraphs.append(f"[{stamp(started)}] " + " ".join(current))
    return "\n\n".join(paragraphs)


def extract_youtube(url: str, transport: httpx.BaseTransport | None = None) -> ExtractedDoc:
    vid = video_id(url)
    if vid is None:
        raise IngestError(tr("Địa chỉ YouTube không hợp lệ."))
    try:
        with _client(transport) as client:
            data = _player(client, vid, _watch_page(client, vid))
            _check_playable(data)
            details = data.get("videoDetails") or {}
            tracks = (((data.get("captions") or {}).get("playerCaptionsTracklistRenderer") or {})
                      .get("captionTracks") or [])
            track = pick_track(tracks)
            if track is None or not track.get("baseUrl"):
                raise IngestError(tr("Video này không có phụ đề (kể cả phụ đề tự động) nên chưa đọc được. "
                                     "Bạn có thể dán bản ghi lời bằng \"Dán văn bản\"."))
            resp = client.get(_safe_caption_url(str(track["baseUrl"])))
            if resp.status_code >= 400 or len(resp.content) > MAX_TRANSCRIPT_BYTES:
                raise IngestError(tr("Không đọc được phụ đề của video này."))
            lines = parse_caption_xml(resp.text)
    except httpx.TimeoutException as exc:
        raise IngestError(tr("Hết thời gian chờ khi tải phụ đề YouTube. Hãy thử lại sau.")) from exc
    except httpx.HTTPError as exc:
        raise IngestError(tr("Không tải được phụ đề YouTube: {error}.", error=exc.__class__.__name__)) from exc

    body = clean_text(to_paragraphs(lines))
    if not has_meaningful_text(body):
        raise IngestError(tr("Phụ đề của video này gần như không có chữ."))
    title = clean_text(str(details.get("title") or ""))[:200] or None
    author = clean_text(str(details.get("author") or ""))
    header = [f"# {title}" if title else None, author or None, WATCH_URL.format(id=vid)]
    text = "\n".join(h for h in header if h) + "\n\n" + body
    meta = {
        "final_url": WATCH_URL.format(id=vid),
        "youtube": {
            "video_id": vid,
            "author": author or None,
            "length_seconds": int(details["lengthSeconds"]) if str(details.get("lengthSeconds", "")).isdigit() else None,
            "caption_lang": track.get("languageCode"),
            "caption_name": _track_name(track) or None,
            "auto_captions": track.get("kind") == "asr",
        },
    }
    log.info("YouTube %s: %d dòng phụ đề (%s)", vid, len(lines), json.dumps(meta["youtube"], ensure_ascii=False))
    return ExtractedDoc(text=text, title=title, meta=meta)
