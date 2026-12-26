from __future__ import annotations

import json

import httpx
import pytest
from conftest import wait_for_source

from app.ingest import youtube as yt
from app.ingest.base import IngestError

VID = "aircAruvnKk"
CAPTIONS = (
    '<?xml version="1.0" encoding="utf-8" ?><transcript>'
    '<text start="0.5" dur="2">Mạng nơ-ron là gì?</text>'
    '<text start="3" dur="2">Nó học từ &amp;quot;dữ liệu&amp;quot;.</text>'
    '<text start="65" dur="2">Phần hai: <font color="#fff">lớp ẩn</font></text>'
    '<text start="3700" dur="2">Kết thúc</text>'
    "</transcript>"
)


def player(tracks=None, status="OK"):
    return {
        "playabilityStatus": {"status": status},
        "videoDetails": {"title": "Mạng nơ-ron", "author": "Kênh Học", "lengthSeconds": "3710"},
        "captions": {"playerCaptionsTracklistRenderer": {"captionTracks": tracks if tracks is not None else [
            {"baseUrl": "https://www.youtube.com/api/timedtext?v=x&lang=en&fmt=srv3", "languageCode": "en",
             "kind": "asr", "name": {"runs": [{"text": "English (auto)"}]}},
            {"baseUrl": "https://www.youtube.com/api/timedtext?v=x&lang=vi", "languageCode": "vi",
             "name": {"simpleText": "Tiếng Việt"}},
        ]}},
    }


def transport(data: dict | None = None, page: str | None = None, captions: str = CAPTIONS, seen: list | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(str(request.url))
        if request.url.path == "/watch":
            return httpx.Response(200, text=page if page is not None else
                                  '<script>ytcfg.set({"INNERTUBE_API_KEY": "KEY123"})</script>')
        if request.url.path == "/youtubei/v1/player":
            body = json.loads(request.content)
            assert body["videoId"] == VID and request.url.params["key"] == "KEY123"
            return httpx.Response(200, json=data if data is not None else player())
        if request.url.path == "/api/timedtext":
            return httpx.Response(200, text=captions)
        return httpx.Response(404)

    return httpx.MockTransport(handler)


@pytest.mark.parametrize("url", [
    f"https://www.youtube.com/watch?v={VID}&t=30s",
    f"youtube.com/watch?v={VID}",
    f"https://youtu.be/{VID}?si=abc",
    f"https://m.youtube.com/shorts/{VID}",
    f"https://www.youtube.com/embed/{VID}",
    f"https://music.youtube.com/watch?list=x&v={VID}",
    f"https://www.youtube.com/live/{VID}",
])
def test_video_id_variants(url):
    assert yt.video_id(url) == VID


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=short",
    "https://www.youtube.com/@channel",
    "https://example.com/watch?v=aircAruvnKk",
    "https://notyoutube.com/watch?v=aircAruvnKk",
    "https://www.youtube.com/playlist?list=PL123",
])
def test_non_video_urls(url):
    assert yt.video_id(url) is None


def test_extract_prefers_manual_preferred_language_and_groups_by_minute():
    seen: list[str] = []
    doc = yt.extract_youtube(f"https://youtu.be/{VID}", transport=transport(seen=seen))
    assert doc.title == "Mạng nơ-ron"
    assert doc.text.startswith("# Mạng nơ-ron\nKênh Học\nhttps://www.youtube.com/watch?v=aircAruvnKk\n\n")
    assert "[00:00] Mạng nơ-ron là gì? Nó học từ \"dữ liệu\"." in doc.text
    assert "[01:05] Phần hai: lớp ẩn" in doc.text
    assert "[1:01:40] Kết thúc" in doc.text
    assert doc.meta["final_url"] == f"https://www.youtube.com/watch?v={VID}"
    assert doc.meta["youtube"]["caption_lang"] == "vi" and doc.meta["youtube"]["auto_captions"] is False
    assert doc.meta["youtube"]["length_seconds"] == 3710
    assert any("lang=vi" in u for u in seen) and not any("lang=en" in u for u in seen)


def test_falls_back_to_auto_captions():
    tracks = [{"baseUrl": "https://www.youtube.com/api/timedtext?lang=de", "languageCode": "de", "kind": "asr"}]
    doc = yt.extract_youtube(f"https://youtu.be/{VID}", transport=transport(player(tracks)))
    assert doc.meta["youtube"]["auto_captions"] is True and doc.meta["youtube"]["caption_lang"] == "de"


def test_pick_track_order():
    tracks = [{"languageCode": "en", "kind": "asr"}, {"languageCode": "de"}, {"languageCode": "en"}]
    assert yt.pick_track(tracks) == {"languageCode": "en"}
    assert yt.pick_track([]) is None


@pytest.mark.parametrize("langs,expected", [
    (["fr", "en-US"], "en-US"),  # issue #211 rows, in both orders
    (["en-US", "fr"], "en-US"),
    (["de", "zh-CN"], "zh-CN"),
    (["zh-CN", "de"], "zh-CN"),
    (["ar", "en-GB"], "en-GB"),
    (["en-GB", "ar"], "en-GB"),
    (["de", "zh-TW"], "zh-TW"),  # zh-TW counts as zh-Hant
    (["de", "es-419"], "es-419"),  # regional variant counts as its language
    (["en-US", "en"], "en"),  # an exact code beats a regional variant
    (["zh-CN", "zh-Hans"], "zh-Hans"),
])
def test_pick_track_regional_language_codes(langs, expected):
    tracks = [{"languageCode": lang} for lang in langs]
    assert yt.pick_track(tracks) == {"languageCode": expected}


@pytest.mark.parametrize("data,expected", [
    (player([]), "không có phụ đề"),
    (player(status="LOGIN_REQUIRED"), "cần đăng nhập"),
    (player(status="ERROR"), "không tồn tại"),
    (player(status="UNPLAYABLE"), "không phát được"),
])
def test_clear_errors(data, expected):
    with pytest.raises(IngestError) as err:
        yt.extract_youtube(f"https://youtu.be/{VID}", transport=transport(data))
    assert expected in str(err.value)


def test_missing_api_key_and_foreign_caption_host_are_rejected():
    with pytest.raises(IngestError):
        yt.extract_youtube(f"https://youtu.be/{VID}", transport=transport(page="<html></html>"))
    evil = player([{"baseUrl": "https://evil.example/api/timedtext", "languageCode": "vi"}])
    with pytest.raises(IngestError):
        yt.extract_youtube(f"https://youtu.be/{VID}", transport=transport(evil))
    local = player([{"baseUrl": "http://www.youtube.com/api/timedtext", "languageCode": "vi"}])
    with pytest.raises(IngestError):
        yt.extract_youtube(f"https://youtu.be/{VID}", transport=transport(local))


def test_caption_xml_ignores_entities():
    xml = ('<?xml version="1.0"?><!DOCTYPE t [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
           '<transcript><text start="1">Xin &x; chào</text></transcript>')
    lines = yt.parse_caption_xml(xml)
    assert lines and "root:" not in lines[0][1]


def test_add_youtube_source_through_api(client, notebook, monkeypatch):
    real = yt.extract_youtube
    monkeypatch.setattr(yt, "extract_youtube", lambda url: real(url, transport=transport()))
    r = client.post(f"/api/notebooks/{notebook['id']}/sources/url",
                    json={"url": f"https://youtu.be/{VID}"})
    assert r.status_code in (200, 201, 202)
    src = wait_for_source(client, r.json()["id"])
    assert src["status"] == "ready", src.get("error")
    assert src["title"] == "Mạng nơ-ron" and src["type"] == "url"
    assert src["url"] == f"https://www.youtube.com/watch?v={VID}"
    content = client.get(f"/api/sources/{src['id']}/content").json()
    assert "[01:05] Phần hai: lớp ẩn" in content["text"]
