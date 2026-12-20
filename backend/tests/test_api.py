"""Comprehensive unit and API tests for ClipVault backend."""

from __future__ import annotations

import asyncio
import base64
import os
import socket
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import httpx
import pytest
from fastapi.testclient import TestClient

# Ensure backend/ is importable when invoking `pytest` directly
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import downloader, security  # noqa: E402
from app.config import Settings  # noqa: E402
from app.main import app  # noqa: E402


def _mock_public_dns(monkeypatch: pytest.MonkeyPatch, ip: str = "93.184.216.34") -> None:
    """Stub socket.getaddrinfo and httpx HEAD preflight for deterministic offline tests."""

    def fake_getaddrinfo(host: str, port: Any, *args: Any, **kwargs: Any) -> list[Any]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, int(port or 443)))]

    async def fake_head(self: httpx.AsyncClient, url: str, *args: Any, **kwargs: Any) -> httpx.Response:
        return httpx.Response(200, request=httpx.Request("HEAD", url))

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(httpx.AsyncClient, "head", fake_head)


class _DummyYDL:
    """Configurable mock replacement for yt_dlp.YoutubeDL."""

    calls: list[dict[str, Any]] = []
    seen_cookie_contents: list[str] = []
    side_effects: list[Any] = []
    download_content: bytes = b"FAKE_MP4_STREAM_PAYLOAD" * 10000  # > 64KB chunk size
    download_ext: str = "mp4"

    def __init__(self, opts: dict[str, Any]) -> None:
        self.opts = opts
        _DummyYDL.calls.append(opts)
        cookiefile = opts.get("cookiefile")
        if cookiefile and Path(cookiefile).exists():
            _DummyYDL.seen_cookie_contents.append(Path(cookiefile).read_text(encoding="utf-8"))

    def __enter__(self) -> _DummyYDL:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        return False

    def extract_info(self, url: str, download: bool = False) -> dict[str, Any]:
        if _DummyYDL.side_effects:
            outcome = _DummyYDL.side_effects.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            info = outcome
        else:
            info = {
                "id": "vid123",
                "title": "Тестовое видео для iOS",
                "uploader": "ClipCreator",
                "webpage_url": url,
                "duration": 42,
                "thumbnail": "https://cdn.example.com/thumb.jpg",
                "extractor_key": "TikTok",
                "formats": [
                    {"vcodec": "avc1", "acodec": "none", "width": 1080, "height": 1920, "tbr": 2500},
                    {"vcodec": "avc1", "acodec": "none", "width": 720, "height": 1280, "tbr": 1200},
                    {"vcodec": "avc1", "acodec": "none", "width": 480, "height": 854, "tbr": 700},
                    {"vcodec": "none", "acodec": "mp4a", "abr": 128},
                ],
            }

        if download:
            match_filter = self.opts.get("match_filter")
            if match_filter is not None:
                match_filter(info, incomplete=False)
            outtmpl = self.opts["outtmpl"]
            out_path = Path(outtmpl.replace("%(id)s", str(info["id"])).replace("%(ext)s", _DummyYDL.download_ext))
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(_DummyYDL.download_content)

        return info


@pytest.fixture(autouse=True)
def reset_dummy_ydl() -> None:
    _DummyYDL.calls = []
    _DummyYDL.seen_cookie_contents = []
    _DummyYDL.side_effects = []
    _DummyYDL.download_content = b"FAKE_MP4_STREAM_PAYLOAD" * 10000
    _DummyYDL.download_ext = "mp4"


def test_root_and_health() -> None:
    with TestClient(app) as client:
        root_res = client.get("/")
        assert root_res.status_code == 200
        assert root_res.json() == {
            "service": "clipvault-api",
            "docs": "/docs",
            "health": "/health",
        }

        health_res = client.get("/health")
        assert health_res.status_code == 200
        body = health_res.json()
        assert body["status"] == "ok"
        assert body["service"] == "clipvault-api"
        assert body["version"] == "1.0.0"
        assert isinstance(body["yt_dlp_version"], str) and body["yt_dlp_version"]
        assert isinstance(body["ffmpeg_available"], bool)


def test_platforms_endpoint() -> None:
    with TestClient(app) as client:
        res = client.get("/api/v1/platforms")
        assert res.status_code == 200
        body = res.json()
        assert "TikTok" in body["featured"]
        assert "YouTube" in body["featured"]
        assert "Instagram" in body["featured"]
        assert "X (Twitter)" in body["featured"]
        assert body["total_supported_note"] == "1000+ сайтов через yt-dlp"


def test_extract_url_from_share_text(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_public_dns(monkeypatch)
    raw = "Смотри какое крутое видео! https://www.tiktok.com/@user/video/7321?lang=ru! Супер!"
    extracted = asyncio.run(security.validate_safe_url(raw))
    assert extracted == "https://www.tiktok.com/@user/video/7321?lang=ru"


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://localhost/admin",
        "http://127.0.0.1:8000/secret",
        "http://169.254.169.254/latest/meta-data/",
        "http://192.168.1.1/login",
        "http://10.0.0.5/internal",
        "http://[::1]/loopback",
        "http://[::ffff:127.0.0.1]/mapped",
        "http://[2002:7f00:1::]/sixtofour",
        "file:///etc/passwd",
        "ftp://example.com/video.mp4",
        "not a url at all",
    ],
)
def test_ssrf_blocking_on_extract_and_download(bad_url: str) -> None:
    with TestClient(app) as client:
        res_extract = client.post("/api/v1/extract", json={"url": bad_url})
        assert res_extract.status_code == 400
        assert res_extract.json()["error_code"] == "INVALID_URL"

        res_download = client.get("/api/v1/download", params={"url": bad_url, "format_id": "best"})
        assert res_download.status_code == 400
        assert res_download.json()["error_code"] == "INVALID_URL"


def test_ssrf_blocking_dns_rebinding_private_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_public_dns(monkeypatch, ip="192.168.10.50")
    with TestClient(app) as client:
        res = client.post("/api/v1/extract", json={"url": "https://rebind.example.com/video"})
        assert res.status_code == 400
        assert res.json()["error_code"] == "INVALID_URL"


def test_extract_curated_formats_and_share_text(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/extract",
            json={"url": "Посмотри ролик: https://www.tiktok.com/@creator/video/12345)"},
        )

    assert res.status_code == 200
    data = res.json()
    assert data["id"] == "vid123"
    assert data["platform"] == "tiktok"
    assert data["platform_name"] == "TikTok"
    assert data["duration"] == 42
    assert data["title"] == "Тестовое видео для iOS"

    format_ids = [f["id"] for f in data["formats"]]
    assert format_ids == ["best_1080", "best_720", "best_480", "best", "audio_mp3"]


def test_extract_filters_unavailable_higher_resolutions(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    _DummyYDL.side_effects = [
        {
            "id": "hd720",
            "title": "720p Clip",
            "duration": 15,
            "extractor_key": "Instagram",
            "formats": [
                {"vcodec": "avc1", "acodec": "mp4a", "width": 1280, "height": 720, "filesize": 5000000},
                {"vcodec": "avc1", "acodec": "mp4a", "width": 854, "height": 480, "filesize": 2500000},
            ],
        }
    ]

    with TestClient(app) as client:
        res = client.post("/api/v1/extract", json={"url": "https://www.instagram.com/reel/abc/"})

    assert res.status_code == 200
    data = res.json()
    assert data["platform"] == "instagram"
    assert data["platform_name"] == "Instagram"
    format_ids = [f["id"] for f in data["formats"]]
    assert "best_1080" not in format_ids
    assert format_ids == ["best_720", "best_480", "best", "audio_mp3"]


def test_youtube_client_profile_fallback_and_cookies(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    cookies_raw = "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t0\tSID\tsecret\n"
    monkeypatch.setenv("YTDLP_COOKIES_B64", base64.b64encode(cookies_raw.encode()).decode())

    _DummyYDL.side_effects = [
        Exception("Sign in to confirm you're not a bot"),
        {
            "id": "yt_short_1",
            "title": "YouTube Fallback Video",
            "duration": 30,
            "extractor_key": "Youtube",
            "formats": [
                {"vcodec": "avc1", "acodec": "mp4a", "width": 1920, "height": 1080},
            ],
        },
    ]

    with TestClient(app) as client:
        res = client.post("/api/v1/extract", json={"url": "https://youtube.com/shorts/yt_short_1"})

    assert res.status_code == 200
    assert res.json()["platform"] == "youtube"
    assert len(_DummyYDL.calls) == 2
    assert _DummyYDL.calls[1]["extractor_args"] == {"youtube": {"player_client": ["tv_embedded", "web"]}}
    assert _DummyYDL.seen_cookie_contents[0] == cookies_raw
    # Temporary cookies file must be deleted after yt-dlp call finishes
    cookie_path = _DummyYDL.calls[0]["cookiefile"]
    assert not Path(cookie_path).exists()


def test_download_post_and_get_streaming_with_temp_cleanup(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: False)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))

    with TestClient(app) as client:
        # POST download
        res_post = client.post(
            "/api/v1/download",
            json={"url": "https://x.com/user/status/12345", "format_id": "best_720"},
        )
        assert res_post.status_code == 200
        assert res_post.content == _DummyYDL.download_content
        assert res_post.headers["content-length"] == str(len(_DummyYDL.download_content))
        assert res_post.headers["x-video-platform"] == "twitter"
        assert res_post.headers["x-media-ext"] == "mp4"
        assert unquote(res_post.headers["x-video-title"]) == "Тестовое видео для iOS"
        assert "filename*=UTF-8''" in res_post.headers["content-disposition"]
        # Temp dir must be removed immediately after streaming finishes
        assert list(tmp_path.iterdir()) == []

        # GET download
        res_get = client.get(
            "/api/v1/download",
            params={"url": "https://x.com/user/status/12345", "format_id": "best_720"},
        )
        assert res_get.status_code == 200
        assert res_get.content == _DummyYDL.download_content
        assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("exc_msg", "expected_code", "expected_status"),
    [
        ("ERROR: Sign in to confirm you’re not a bot", "BOT_CHECK", 403),
        ("ERROR: This video is private", "PRIVATE_VIDEO", 403),
        ("ERROR: Unsupported URL: https://example.com", "UNSUPPORTED_URL", 400),
        ("ERROR: Something unexpected happened", "EXTRACTION_FAILED", 502),
    ],
)
def test_error_code_mapping(
    monkeypatch: pytest.MonkeyPatch,
    exc_msg: str,
    expected_code: str,
    expected_status: int,
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    # Use a non-YouTube URL so single attempt fails directly
    _DummyYDL.side_effects = [Exception(exc_msg)]

    with TestClient(app) as client:
        res = client.post("/api/v1/extract", json={"url": "https://vimeo.com/123456"})

    assert res.status_code == expected_status
    body = res.json()
    assert body["error_code"] == expected_code
    assert isinstance(body["detail"], str) and len(body["detail"]) > 0


def test_duration_too_long_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    _DummyYDL.side_effects = [
        {
            "id": "long1",
            "title": "Very Long Video",
            "duration": 1500,
            "extractor_key": "Vimeo",
            "formats": [],
        }
    ]

    with TestClient(app) as client:
        res = client.post("/api/v1/extract", json={"url": "https://vimeo.com/999"})

    assert res.status_code == 400
    assert res.json()["error_code"] == "TOO_LONG"


def test_server_busy_when_semaphore_exhausted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))

    # Reset and exhaust semaphore with limit=1
    sem = downloader.get_download_semaphore(1)

    async def run_test() -> None:
        await sem.acquire()
        try:
            cfg = Settings(
                tmp_base_dir=tmp_path,
                max_concurrent_downloads=1,
                download_semaphore_timeout=0.05,
            )
            with pytest.raises(downloader.MediaError) as exc_info:
                await downloader.download_media("https://vimeo.com/123", "best", settings=cfg)
            assert exc_info.value.error_code == "SERVER_BUSY"
            assert exc_info.value.status_code == 503
        finally:
            sem.release()

    asyncio.run(run_test())


def test_cleanup_expired_temp_dirs(tmp_path: Path) -> None:
    stale_dir = tmp_path / "stale_job"
    fresh_dir = tmp_path / "fresh_job"
    stale_dir.mkdir()
    fresh_dir.mkdir()
    (stale_dir / "video.mp4").write_bytes(b"old")
    (fresh_dir / "video.mp4").write_bytes(b"new")

    old_time = time.time() - 1000
    os.utime(stale_dir, (old_time, old_time))

    removed = downloader.cleanup_expired_temp_dirs(tmp_path, ttl_seconds=900)
    assert removed == 1
    assert not stale_dir.exists()
    assert fresh_dir.exists()


def test_audio_mp3_download_and_invalid_body_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: True)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))
    _DummyYDL.download_ext = "mp3"
    _DummyYDL.download_content = b"ID3_FAKE_MP3_BYTES" * 100

    with TestClient(app) as client:
        res_audio = client.post(
            "/api/v1/download",
            json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "format_id": "audio_mp3"},
        )
        assert res_audio.status_code == 200
        assert res_audio.headers["x-media-ext"] == "mp3"
        assert res_audio.headers["content-type"] == "audio/mpeg"
        assert res_audio.content == _DummyYDL.download_content
        assert list(tmp_path.iterdir()) == []

        res_bad_body = client.post("/api/v1/extract", json={})
        assert res_bad_body.status_code == 400
        assert res_bad_body.json()["error_code"] == "INVALID_URL"


def test_ssrf_blocking_http_redirect_to_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_public_dns(monkeypatch)

    async def fake_head_redirect(
        self: httpx.AsyncClient, url: str, *args: Any, **kwargs: Any
    ) -> httpx.Response:
        return httpx.Response(
            302,
            headers={"Location": "http://169.254.169.254/latest/meta-data/"},
            request=httpx.Request("HEAD", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "head", fake_head_redirect)

    with pytest.raises(security.UrlValidationError) as exc_info:
        asyncio.run(security.resolve_safe_redirects("https://redirect.example.com/clip"))
    assert exc_info.value.error_code == "INVALID_URL"

    with TestClient(app) as client:
        res = client.post("/api/v1/extract", json={"url": "https://redirect.example.com/clip"})
        assert res.status_code == 400
        assert res.json()["error_code"] == "INVALID_URL"


def test_detect_platform_does_not_mangle_wwe_or_wx() -> None:
    assert downloader.detect_platform("https://www.wwe.com/videos/clip") == ("other", "Другой сайт")
    assert downloader.detect_platform("https://wwe.com/videos/clip") == ("other", "Другой сайт")
    # `.lstrip("www.")` would turn "www.wx.com" into "x.com" and falsely match Twitter
    assert downloader.detect_platform("https://www.wx.com/videos/clip") == ("other", "Другой сайт")


def test_ensure_ios_compatible_mp4_copies_h264_and_transcodes_opus(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    src = tmp_path / "clip.mp4"
    src.write_bytes(b"source")

    captured_cmds: list[list[str]] = []

    def fake_run(cmd: list[str], *args: Any, **kwargs: Any) -> Any:
        captured_cmds.append(cmd)
        Path(cmd[-1]).write_bytes(b"remuxed_mp4")
        return None

    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: True)
    monkeypatch.setattr(downloader, "_probe_codecs", lambda _p: ("h264", "opus"))
    monkeypatch.setattr(downloader.subprocess, "run", fake_run)

    out = downloader._ensure_ios_compatible_mp4(src, tmp_path)
    assert out.exists()
    assert len(captured_cmds) == 1
    cmd = captured_cmds[0]
    assert "-c:v" in cmd and cmd[cmd.index("-c:v") + 1] == "copy"
    assert "-c:a" in cmd and cmd[cmd.index("-c:a") + 1] == "aac"
    assert "libx264" not in cmd
    assert "+faststart" in cmd


def test_download_single_extract_call_and_too_long_match_filter(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: False)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))

    with TestClient(app) as client:
        res_ok = client.post(
            "/api/v1/download",
            json={"url": "https://vimeo.com/123", "format_id": "best"},
        )
        assert res_ok.status_code == 200
        assert len(_DummyYDL.calls) == 1

        _DummyYDL.calls.clear()
        _DummyYDL.side_effects = [
            {
                "id": "too_long_vid",
                "title": "Long Video",
                "duration": 1500,
                "extractor_key": "Vimeo",
                "formats": [],
            }
        ]
        res_long = client.post(
            "/api/v1/download",
            json={"url": "https://vimeo.com/999", "format_id": "best"},
        )
        assert res_long.status_code == 400
        assert res_long.json()["error_code"] == "TOO_LONG"
        assert len(_DummyYDL.calls) == 1
        assert list(tmp_path.iterdir()) == []

