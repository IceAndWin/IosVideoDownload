"""Comprehensive unit and API tests for ClipVault backend."""

from __future__ import annotations

import asyncio
import base64
import os
import socket
import struct
import sys
import threading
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
from app.jobs import MAX_STORED_JOBS, JobManager, job_manager  # noqa: E402
from app.main import app, create_app  # noqa: E402
from app.rate_limit import (  # noqa: E402
    SlidingWindowRateLimiter,
    daily_download_limiter,
    rate_limiter,
)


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
    downloader.clear_extract_cache()
    job_manager.clear_all()
    rate_limiter.clear()
    daily_download_limiter.clear()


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
    assert _DummyYDL.calls[1]["extractor_args"] == {"youtube": {"player_client": ["web_safari", "web"]}}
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
        ("ERROR: [youtube] aO8X89Zrzq4: This video is not available", "GEO_BLOCKED", 403),
        ("The uploader has not made this video available in your country", "GEO_BLOCKED", 403),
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


def test_youtube_geo_blocked_allows_profile_fallback_and_reports_best_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)

    # First profile says unavailable, second profile succeeds -> should fallback and succeed
    _DummyYDL.side_effects = [
        Exception("ERROR: [youtube] aO8X89Zrzq4: This video is not available"),
        {
            "id": "yt_geo_fallback",
            "title": "Fallback Success",
            "duration": 20,
            "extractor_key": "Youtube",
            "formats": [{"vcodec": "avc1", "acodec": "mp4a", "width": 1280, "height": 720}],
        },
    ]

    with TestClient(app) as client:
        res_ok = client.post("/api/v1/extract", json={"url": "https://www.youtube.com/watch?v=yt_geo_fallback"})

    assert res_ok.status_code == 200
    assert len(_DummyYDL.calls) == 2

    # All profiles fail, one with GEO_BLOCKED and later with generic error -> still raises GEO_BLOCKED
    _DummyYDL.calls = []
    _DummyYDL.side_effects = [
        Exception("ERROR: [youtube] aO8X89Zrzq4: This video is not available"),
        Exception("ERROR: Something unexpected happened"),
    ]

    with TestClient(app) as client:
        res_err = client.post("/api/v1/extract", json={"url": "https://www.youtube.com/watch?v=aO8X89Zrzq4"})

    assert res_err.status_code == 403
    assert res_err.json()["error_code"] == "GEO_BLOCKED"
    assert len(_DummyYDL.calls) == 2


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
    active_child_dir = tmp_path / "active_child_job"
    stale_dir.mkdir()
    fresh_dir.mkdir()
    active_child_dir.mkdir()
    stale_file = stale_dir / "video.mp4"
    stale_file.write_bytes(b"old")
    (fresh_dir / "video.mp4").write_bytes(b"new")
    (active_child_dir / "video.mp4").write_bytes(b"just-written")

    old_time = time.time() - 1000
    os.utime(stale_file, (old_time, old_time))
    os.utime(stale_dir, (old_time, old_time))
    # Directory mtime is old, but child file is fresh -> must NOT be deleted mid-download
    os.utime(active_child_dir, (old_time, old_time))

    removed = downloader.cleanup_expired_temp_dirs(tmp_path, ttl_seconds=900)
    assert removed == 1
    assert not stale_dir.exists()
    assert fresh_dir.exists()
    assert active_child_dir.exists()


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

    class _FakePopen:
        returncode = 0

        def __init__(self, cmd: list[str], *args: Any, **kwargs: Any) -> None:
            captured_cmds.append(cmd)
            Path(cmd[-1]).write_bytes(b"remuxed_mp4")

        def poll(self) -> int:
            return self.returncode

        def terminate(self) -> None:
            return None

        def kill(self) -> None:
            return None

        def wait(self, timeout: float | None = None) -> int:
            return self.returncode

    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: True)
    monkeypatch.setattr(downloader, "_probe_codecs", lambda _p: ("h264", "opus"))
    monkeypatch.setattr(downloader.subprocess, "Popen", _FakePopen)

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


def _make_mp4_box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), box_type) + payload


def test_extract_cache_ttl_and_max_size(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)

    with TestClient(app) as client:
        res1 = client.post("/api/v1/extract", json={"url": "https://www.tiktok.com/@u/video/111"})
        res2 = client.post("/api/v1/extract", json={"url": "https://www.tiktok.com/@u/video/111"})

    assert res1.status_code == 200
    assert res2.status_code == 200
    assert len(_DummyYDL.calls) == 1

    # Verify bounded LRU eviction (max 50 entries)
    for i in range(55):
        downloader._set_cached_extract_info(f"https://example.com/v/{i}", {"id": str(i)})
    assert len(downloader._EXTRACT_CACHE) == 50
    assert downloader._get_cached_extract_info("https://example.com/v/0") is None
    assert downloader._get_cached_extract_info("https://example.com/v/54") == {"id": "54"}


def test_mp4_has_faststart_skips_redundant_ffmpeg_pass(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    faststart_mp4 = tmp_path / "faststart.mp4"
    faststart_mp4.write_bytes(
        _make_mp4_box(b"ftyp", b"isom\x00\x00\x02\x00isommp41")
        + _make_mp4_box(b"moov", b"\x00" * 16)
        + _make_mp4_box(b"mdat", b"\x00" * 32)
    )
    non_faststart_mp4 = tmp_path / "non_faststart.mp4"
    non_faststart_mp4.write_bytes(
        _make_mp4_box(b"ftyp", b"isom\x00\x00\x02\x00isommp41")
        + _make_mp4_box(b"mdat", b"\x00" * 32)
        + _make_mp4_box(b"moov", b"\x00" * 16)
    )

    assert downloader._mp4_has_faststart(faststart_mp4) is True
    assert downloader._mp4_has_faststart(non_faststart_mp4) is False

    captured_cmds: list[list[str]] = []

    class _FakePopen:
        returncode = 0

        def __init__(self, cmd: list[str], *args: Any, **kwargs: Any) -> None:
            captured_cmds.append(cmd)
            Path(cmd[-1]).write_bytes(b"remuxed_faststart")

        def poll(self) -> int:
            return self.returncode

        def terminate(self) -> None:
            return None

        def kill(self) -> None:
            return None

        def wait(self, timeout: float | None = None) -> int:
            return self.returncode

    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: True)
    monkeypatch.setattr(downloader, "_probe_codecs", lambda _p: ("h264", "aac"))
    monkeypatch.setattr(downloader.subprocess, "Popen", _FakePopen)

    # Faststart MP4 should be returned directly without invoking ffmpeg
    out_fast = downloader._ensure_ios_compatible_mp4(faststart_mp4, tmp_path)
    assert out_fast == faststart_mp4
    assert captured_cmds == []

    # Non-faststart MP4 should run ffmpeg -c copy -movflags +faststart
    out_slow = downloader._ensure_ios_compatible_mp4(non_faststart_mp4, tmp_path)
    assert out_slow != non_faststart_mp4
    assert len(captured_cmds) == 1
    assert "-movflags" in captured_cmds[0]
    assert "+faststart" in captured_cmds[0]


def test_direct_proxy_stream_tiktok_and_upstream_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: False)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))

    tiktok_info = {
        "id": "tt777",
        "title": "TikTok Direct Clip",
        "uploader": "ttuser",
        "webpage_url": "https://www.tiktok.com/@ttuser/video/777",
        "duration": 20,
        "extractor_key": "TikTok",
        "http_headers": {"User-Agent": "ClipVaultTest/1.0", "Referer": "https://www.tiktok.com/"},
        "formats": [
            {
                "format_id": "h264_1080",
                "url": "https://cdn.tiktok.example.com/clip_1080.mp4",
                "ext": "mp4",
                "protocol": "https",
                "vcodec": "h264",
                "acodec": None,
                "width": 1080,
                "height": 1920,
                "filesize": 128 * 1024,
            }
        ],
    }
    _DummyYDL.side_effects = [tiktok_info]

    upstream_payload = b"DIRECT_TIKTOK_MP4_STREAM_" * 4096
    captured_upstream_headers: list[dict[str, str]] = []
    upstream_status = 200

    class _FakeUpstreamStreamResponse:
        def __init__(self, status_code: int, body: bytes) -> None:
            self.status_code = status_code
            self._body = body
            self.headers = httpx.Headers({"content-length": str(len(body))})

        async def aiter_bytes(self, chunk_size: int = 65536):
            for idx in range(0, len(self._body), chunk_size):
                yield self._body[idx : idx + chunk_size]

        async def aclose(self) -> None:
            return None

    async def fake_send(
        self: httpx.AsyncClient, request: httpx.Request, *, stream: bool = False, **kwargs: Any
    ) -> Any:
        captured_upstream_headers.append(dict(request.headers))
        return _FakeUpstreamStreamResponse(upstream_status, upstream_payload)

    monkeypatch.setattr(httpx.AsyncClient, "send", fake_send)

    with TestClient(app) as client:
        # 1. Extract populates _EXTRACT_CACHE
        res_extract = client.post(
            "/api/v1/extract",
            json={"url": "https://www.tiktok.com/@ttuser/video/777"},
        )
        assert res_extract.status_code == 200
        assert len(_DummyYDL.calls) == 1

        # 2. POST /api/v1/jobs returns instant mode="direct" using cache (0 extra yt-dlp calls)
        res_job = client.post(
            "/api/v1/jobs",
            json={"url": "https://www.tiktok.com/@ttuser/video/777", "format_id": "best_1080"},
        )
        assert res_job.status_code == 200
        assert res_job.json() == {
            "job_id": "direct",
            "mode": "direct",
            "status": "ready",
            "stage": "ready",
            "percent": 100.0,
            "speed_bps": None,
            "eta_seconds": None,
            "detail": None,
            "error_code": None,
            "download_token": None,
        }
        assert len(_DummyYDL.calls) == 1

        # 3. POST /api/v1/download streams directly via proxy with X-Stream-Mode: direct-proxy
        res_dl = client.post(
            "/api/v1/download",
            json={"url": "https://www.tiktok.com/@ttuser/video/777", "format_id": "best"},
        )
        assert res_dl.status_code == 200
        assert res_dl.headers["x-stream-mode"] == "direct-proxy"
        assert res_dl.headers["x-media-ext"] == "mp4"
        assert res_dl.headers["x-video-platform"] == "tiktok"
        assert res_dl.headers["content-length"] == str(len(upstream_payload))
        assert res_dl.content == upstream_payload
        assert captured_upstream_headers[0]["user-agent"] == "ClipVaultTest/1.0"
        assert captured_upstream_headers[0]["referer"] == "https://www.tiktok.com/"
        assert len(_DummyYDL.calls) == 1
        assert list(tmp_path.iterdir()) == []

        # 4. Upstream 403 transparently falls back to yt-dlp download_media
        upstream_status = 403
        _DummyYDL.side_effects = [tiktok_info]
        res_fallback = client.post(
            "/api/v1/download",
            json={"url": "https://www.tiktok.com/@ttuser/video/777", "format_id": "best"},
        )
        assert res_fallback.status_code == 200
        assert res_fallback.headers.get("x-stream-mode") is None
        assert res_fallback.content == _DummyYDL.download_content
        assert len(_DummyYDL.calls) == 2
        assert list(tmp_path.iterdir()) == []


def test_direct_proxy_rejects_ssrf_and_av1_and_youtube_dash_downgrade(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)

    # YouTube 1080p DASH + 360p progressive must NOT downgrade to 360p for best_1080, best_720, or best
    yt_dash_info = {
        "id": "yt_dash_1080",
        "title": "YouTube 1080p Video",
        "duration": 95,
        "extractor_key": "Youtube",
        "formats": [
            {
                "format_id": "18",
                "url": "https://rr1.googlevideo.com/360p.mp4",
                "ext": "mp4",
                "protocol": "https",
                "vcodec": "avc1.42001E",
                "acodec": "mp4a.40.2",
                "width": 640,
                "height": 360,
            },
            {
                "format_id": "137",
                "url": "https://rr1.googlevideo.com/1080p.mp4",
                "ext": "mp4",
                "protocol": "https",
                "vcodec": "avc1.640028",
                "acodec": "none",
                "width": 1920,
                "height": 1080,
            },
            {
                "format_id": "140",
                "url": "https://rr1.googlevideo.com/audio.m4a",
                "ext": "m4a",
                "protocol": "https",
                "vcodec": "none",
                "acodec": "mp4a.40.2",
                "abr": 128,
            },
        ],
    }
    _DummyYDL.side_effects = [yt_dash_info]
    with TestClient(app) as client:
        res_extract = client.post(
            "/api/v1/extract",
            json={"url": "https://www.youtube.com/watch?v=yt_dash_1080"},
        )
        assert res_extract.status_code == 200

        for fmt_id in ("best_1080", "best_720", "best"):
            res_job = client.post(
                "/api/v1/jobs",
                json={"url": "https://www.youtube.com/watch?v=yt_dash_1080", "format_id": fmt_id},
            )
            assert res_job.status_code == 200
            body = res_job.json()
            assert body["mode"] == "server_job"
            client.delete(f"/api/v1/jobs/{body['job_id']}")

    # Direct resolver unit checks for AV1 rejection and SSRF stream_url rejection
    downloader.clear_extract_cache()
    downloader._set_cached_extract_info(
        "https://example.com/av1",
        {
            "id": "av1_vid",
            "title": "AV1 Clip",
            "formats": [
                {
                    "url": "https://cdn.example.com/av1.mp4",
                    "ext": "mp4",
                    "protocol": "https",
                    "vcodec": "av01.0.05M.08",
                    "acodec": "mp4a.40.2",
                    "width": 1920,
                    "height": 1080,
                }
            ],
        },
    )
    assert asyncio.run(downloader.resolve_direct_mp4_stream("https://example.com/av1", "best_1080")) is None

    downloader._set_cached_extract_info(
        "https://example.com/ssrf_stream",
        {
            "id": "ssrf_vid",
            "title": "Bad Stream",
            "formats": [
                {
                    "url": "http://127.0.0.1/internal.mp4",
                    "ext": "mp4",
                    "protocol": "https",
                    "vcodec": "avc1",
                    "acodec": "mp4a",
                    "width": 1280,
                    "height": 720,
                }
            ],
        },
    )
    assert (
        asyncio.run(downloader.resolve_direct_mp4_stream("https://example.com/ssrf_stream", "best_720"))
        is None
    )


def test_jobs_lifecycle_progress_stream_and_cancel(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: False)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))

    gate_event = threading.Event()
    observed_hooks_fired = threading.Event()
    job_payload = b"SERVER_JOB_MP4_BYTES_" * 5000

    class _ProgressDummyYDL:
        def __init__(self, opts: dict[str, Any]) -> None:
            self.opts = opts

        def __enter__(self) -> _ProgressDummyYDL:
            return self

        def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
            return False

        def extract_info(self, url: str, download: bool = False) -> dict[str, Any]:
            info = {
                "id": "dash_job_1",
                "title": "YouTube DASH Job",
                "duration": 60,
                "extractor_key": "Youtube",
                "formats": [
                    {"vcodec": "avc1", "acodec": "none", "width": 1920, "height": 1080},
                    {"vcodec": "none", "acodec": "mp4a", "abr": 128},
                ],
            }
            if not download:
                return info

            for hook in self.opts.get("progress_hooks") or []:
                hook(
                    {
                        "status": "downloading",
                        "downloaded_bytes": 500_000,
                        "total_bytes": 1_000_000,
                        "speed": 250_000,
                        "eta": 2,
                    }
                )
            observed_hooks_fired.set()
            # Block briefly until test inspects in-progress state or cancels
            gate_event.wait(timeout=3.0)

            for hook in self.opts.get("progress_hooks") or []:
                hook({"status": "finished"})
            for pphook in self.opts.get("postprocessor_hooks") or []:
                pphook({"status": "started"})

            outtmpl = self.opts["outtmpl"]
            out_path = Path(outtmpl.replace("%(id)s", "dash_job_1").replace("%(ext)s", "mp4"))
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(job_payload)
            return info

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _ProgressDummyYDL)

    with TestClient(app) as client:
        # 1. Start server_job
        res_create = client.post(
            "/api/v1/jobs",
            json={"url": "https://www.youtube.com/watch?v=dash_job_1", "format_id": "best_1080"},
        )
        assert res_create.status_code == 200
        created = res_create.json()
        assert created["mode"] == "server_job"
        assert created["status"] == "downloading"
        job_id = created["job_id"]

        assert observed_hooks_fired.wait(timeout=2.0)

        # 2. Poll progress while downloading
        res_poll = client.get(f"/api/v1/jobs/{job_id}")
        assert res_poll.status_code == 200
        polled = res_poll.json()
        assert polled["status"] == "downloading"
        assert polled["percent"] == 50.0
        assert polled["speed_bps"] == 250_000
        assert polled["eta_seconds"] == 2

        # 3. Downloading /file before ready returns 409 JOB_NOT_READY
        res_early_file = client.get(f"/api/v1/jobs/{job_id}/file")
        assert res_early_file.status_code == 409
        assert res_early_file.json()["error_code"] == "JOB_NOT_READY"

        # 4. Release download gate and wait until ready
        gate_event.set()
        for _ in range(50):
            status_body = client.get(f"/api/v1/jobs/{job_id}").json()
            if status_body["status"] == "ready":
                break
            time.sleep(0.02)
        assert status_body["status"] == "ready"
        assert status_body["stage"] == "ready"
        assert status_body["percent"] == 100.0

        # 5. Stream file and verify cleanup
        res_file = client.get(f"/api/v1/jobs/{job_id}/file")
        assert res_file.status_code == 200
        assert res_file.headers["x-stream-mode"] == "server-job"
        assert res_file.headers["content-length"] == str(len(job_payload))
        assert res_file.content == job_payload
        assert list(tmp_path.iterdir()) == []
        assert client.get(f"/api/v1/jobs/{job_id}").status_code == 404

        # 6. Test DELETE cancel while downloading
        gate_event.clear()
        observed_hooks_fired.clear()
        res_cancel_create = client.post(
            "/api/v1/jobs",
            json={"url": "https://www.youtube.com/watch?v=dash_job_1", "format_id": "best_1080"},
        )
        assert res_cancel_create.status_code == 200
        cancel_job_id = res_cancel_create.json()["job_id"]
        assert observed_hooks_fired.wait(timeout=2.0)

        res_delete = client.delete(f"/api/v1/jobs/{cancel_job_id}")
        assert res_delete.status_code == 200
        assert res_delete.json() == {"status": "cancelled"}
        gate_event.set()
        time.sleep(0.05)

        assert client.get(f"/api/v1/jobs/{cancel_job_id}").status_code == 404
        assert client.delete(f"/api/v1/jobs/{cancel_job_id}").status_code == 404
        assert list(tmp_path.iterdir()) == []




def test_rate_limiting_extract_and_per_ip_isolation(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_EXTRACT_PER_MIN", "2")

    with TestClient(app) as client:
        headers_ip_a = {"X-Forwarded-For": "198.51.100.10, 10.0.0.1"}
        headers_ip_b = {"X-Forwarded-For": "203.0.113.20"}

        for _ in range(2):
            res = client.post(
                "/api/v1/extract",
                json={"url": "https://www.tiktok.com/@u/video/1"},
                headers=headers_ip_a,
            )
            assert res.status_code == 200

        blocked = client.post(
            "/api/v1/extract",
            json={"url": "https://www.tiktok.com/@u/video/1"},
            headers=headers_ip_a,
        )
        assert blocked.status_code == 429
        assert int(blocked.headers["retry-after"]) >= 1
        assert blocked.json() == {
            "detail": "Слишком много запросов. Подождите немного и повторите попытку.",
            "error_code": "RATE_LIMITED",
        }

        # Different client IP in X-Forwarded-For must not be affected
        other_ip_res = client.post(
            "/api/v1/extract",
            json={"url": "https://www.tiktok.com/@u/video/1"},
            headers=headers_ip_b,
        )
        assert other_ip_res.status_code == 200


def test_rate_limiting_download_jobs_and_disabled_toggle(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: False)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_DOWNLOAD_PER_MIN", "2")

    with TestClient(app) as client:
        ip_headers = {"X-Forwarded-For": "198.51.100.44"}

        res_dl = client.post(
            "/api/v1/download",
            json={"url": "https://vimeo.com/111", "format_id": "best"},
            headers=ip_headers,
        )
        assert res_dl.status_code == 200

        res_job = client.post(
            "/api/v1/jobs",
            json={"url": "https://vimeo.com/222", "format_id": "best"},
            headers=ip_headers,
        )
        assert res_job.status_code == 200
        created_job_id = res_job.json()["job_id"]

        # 3rd download/job initiation within window is rate-limited
        res_limited = client.get(
            "/api/v1/download",
            params={"url": "https://vimeo.com/333", "format_id": "best"},
            headers=ip_headers,
        )
        assert res_limited.status_code == 429
        assert res_limited.json()["error_code"] == "RATE_LIMITED"
        assert int(res_limited.headers["retry-after"]) >= 1

        # Job status polling must NOT be throttled by download initiation limit
        for _ in range(5):
            poll = client.get(f"/api/v1/jobs/{created_job_id}", headers=ip_headers)
            assert poll.status_code in (200, 404)

        client.delete(f"/api/v1/jobs/{created_job_id}", headers=ip_headers)

        # Disabling rate limit allows immediate request
        monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
        res_unblocked = client.get(
            "/api/v1/download",
            params={"url": "https://vimeo.com/333", "format_id": "best"},
            headers=ip_headers,
        )
        assert res_unblocked.status_code == 200
        assert list(tmp_path.iterdir()) == []


def test_sliding_window_limiter_bounded_memory_and_expiry() -> None:
    limiter = SlidingWindowRateLimiter(
        window_seconds=60.0,
        max_tracked_ips=5,
        prune_interval_seconds=10.0,
    )

    for idx in range(10):
        allowed, retry_after = limiter.check(f"extract:10.0.0.{idx}", limit=5, now=100.0)
        assert allowed is True
        assert retry_after == 0

    assert limiter.tracked_count == 5

    # After window expires, periodic pruning clears old entries cleanly
    allowed, _ = limiter.check("extract:10.0.0.99", limit=5, now=161.0)
    assert allowed is True
    assert limiter.tracked_count == 1


def test_api_key_guard_optional_and_enforced(monkeypatch: pytest.MonkeyPatch) -> None:
    with TestClient(app) as client:
        # Unset APP_API_KEY -> open access
        monkeypatch.delenv("APP_API_KEY", raising=False)
        assert client.get("/api/v1/platforms").status_code == 200

        # Set APP_API_KEY -> / and /health stay public, /api/v1/* requires X-API-Key
        monkeypatch.setenv("APP_API_KEY", "clipvault-secret-token")
        assert client.get("/").status_code == 200
        assert client.get("/health").status_code == 200

        missing_res = client.get("/api/v1/platforms")
        assert missing_res.status_code == 401
        assert missing_res.json()["error_code"] == "UNAUTHORIZED"

        wrong_res = client.post(
            "/api/v1/extract",
            json={"url": "https://vimeo.com/1"},
            headers={"X-API-Key": "wrong-token"},
        )
        assert wrong_res.status_code == 401
        assert wrong_res.json()["error_code"] == "UNAUTHORIZED"

        ok_res = client.get(
            "/api/v1/platforms",
            headers={"X-API-Key": "clipvault-secret-token"},
        )
        assert ok_res.status_code == 200


def test_security_headers_docs_disable_and_cors_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with TestClient(app) as client:
        res_ok = client.get("/health")
        assert res_ok.status_code == 200
        assert res_ok.headers["x-content-type-options"] == "nosniff"
        assert res_ok.headers["x-frame-options"] == "DENY"
        assert res_ok.headers["referrer-policy"] == "no-referrer"
        assert len(res_ok.headers["x-request-id"]) == 12

        monkeypatch.setenv("APP_API_KEY", "secret-123")
        res_unauth = client.get("/api/v1/platforms")
        assert res_unauth.status_code == 401
        assert res_unauth.headers["x-content-type-options"] == "nosniff"
        assert res_unauth.headers["x-frame-options"] == "DENY"
        assert res_unauth.headers["referrer-policy"] == "no-referrer"
        assert len(res_unauth.headers["x-request-id"]) == 12

    hardened_app = create_app(
        Settings(
            enable_docs=False,
            cors_allowed_origins=("https://app.clipvault.io",),
        )
    )
    with TestClient(hardened_app) as hardened_client:
        assert hardened_client.get("/docs").status_code == 404
        assert hardened_client.get("/redoc").status_code == 404
        assert hardened_client.get("/openapi.json").status_code == 404

        allowed_preflight = hardened_client.options(
            "/api/v1/extract",
            headers={
                "Origin": "https://app.clipvault.io",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert (
            allowed_preflight.headers.get("access-control-allow-origin")
            == "https://app.clipvault.io"
        )

        disallowed_preflight = hardened_client.options(
            "/api/v1/extract",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert disallowed_preflight.headers.get("access-control-allow-origin") is None


def test_client_disconnect_mid_stream_cleans_up_temp_dir_and_upstream(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: False)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))

    # 1. File StreamingResponse aborted mid-stream via OSError in ASGI send
    from app.main import _build_streaming_response

    temp_job_dir = tmp_path / "disconnect_file_job"
    temp_job_dir.mkdir()
    media_file = temp_job_dir / "video.mp4"
    media_file.write_bytes(b"A" * (64 * 1024 * 3))
    media = downloader.DownloadedMedia(
        file_path=media_file,
        temp_dir=temp_job_dir,
        filename="video.mp4",
        title="Disconnect Test",
        platform="vimeo",
        ext="mp4",
        content_type="video/mp4",
        filesize=media_file.stat().st_size,
    )

    resp = _build_streaming_response(media, 64 * 1024)

    async def run_aborted_file_stream() -> None:
        body_chunks = 0

        async def fake_send(message: dict[str, Any]) -> None:
            nonlocal body_chunks
            if message["type"] == "http.response.body":
                body_chunks += 1
                if body_chunks == 1:
                    raise OSError("Client disconnected mid-stream")

        with pytest.raises(OSError):
            await resp.stream_response(fake_send)

    asyncio.run(run_aborted_file_stream())
    assert not temp_job_dir.exists()

    # 2. Direct-proxy StreamingResponse aborted mid-stream closes upstream_resp & client
    downloader.clear_extract_cache()
    downloader._set_cached_extract_info(
        "https://www.tiktok.com/@tt/video/999",
        {
            "id": "tt999",
            "title": "TT Disconnect",
            "extractor_key": "TikTok",
            "formats": [
                {
                    "format_id": "h264",
                    "url": "https://cdn.tiktok.example.com/999.mp4",
                    "ext": "mp4",
                    "protocol": "https",
                    "vcodec": "h264",
                    "acodec": None,
                    "width": 1080,
                    "height": 1920,
                }
            ],
        },
    )

    resp_closed = False
    client_closed = False

    class _AbortUpstreamResp:
        status_code = 200
        headers = httpx.Headers({"content-length": "196608"})

        async def aiter_bytes(self, chunk_size: int = 65536):
            for _ in range(3):
                yield b"X" * chunk_size

        async def aclose(self) -> None:
            nonlocal resp_closed
            resp_closed = True

    async def fake_send_req(
        self: httpx.AsyncClient, request: httpx.Request, *, stream: bool = False, **kwargs: Any
    ) -> Any:
        return _AbortUpstreamResp()

    async def fake_client_aclose(self: httpx.AsyncClient) -> None:
        nonlocal client_closed
        client_closed = True

    monkeypatch.setattr(httpx.AsyncClient, "send", fake_send_req)
    monkeypatch.setattr(httpx.AsyncClient, "aclose", fake_client_aclose)

    from app.main import _handle_download

    async def run_aborted_proxy_stream() -> None:
        proxy_resp = await _handle_download("https://www.tiktok.com/@tt/video/999", "best")
        body_chunks = 0

        async def fake_send(message: dict[str, Any]) -> None:
            nonlocal body_chunks
            if message["type"] == "http.response.body":
                body_chunks += 1
                if body_chunks == 1:
                    raise asyncio.CancelledError()

        with pytest.raises(asyncio.CancelledError):
            await proxy_resp.stream_response(fake_send)

    asyncio.run(run_aborted_proxy_stream())
    assert resp_closed is True
    assert client_closed is True


def test_job_manager_max_capacity_and_expired_cleanup(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert MAX_STORED_JOBS == 10
    manager = JobManager(max_stored_jobs=3)

    async def slow_download(
        url: str,
        format_id: str = "best",
        settings: Settings | None = None,
        progress_callback: Any = None,
        cancel_event: threading.Event | None = None,
    ) -> downloader.DownloadedMedia:
        temp_dir = (settings.tmp_base_dir if settings else tmp_path) / f"job_{url.rsplit('/', 1)[-1]}"
        temp_dir.mkdir(parents=True, exist_ok=True)
        file_path = temp_dir / "clip.mp4"
        file_path.write_bytes(b"DATA")
        await asyncio.sleep(0.01)
        return downloader.DownloadedMedia(
            file_path=file_path,
            temp_dir=temp_dir,
            filename="clip.mp4",
            title="Job Clip",
            platform="youtube",
            ext="mp4",
            content_type="video/mp4",
            filesize=4,
        )

    monkeypatch.setattr("app.jobs.download_media", slow_download)

    async def run_capacity_test() -> None:
        cfg = Settings(tmp_base_dir=tmp_path)
        j1 = manager.create_job("https://youtube.com/watch?v=1", "best", cfg)
        j2 = manager.create_job("https://youtube.com/watch?v=2", "best", cfg)
        j3 = manager.create_job("https://youtube.com/watch?v=3", "best", cfg)
        await asyncio.gather(j1.task, j2.task, j3.task)

        assert manager.job_count == 3
        # Mark j1 as actively streaming so eviction targets j2 (oldest non-streaming ready job)
        state, _ = manager.acquire_file_for_streaming(j1.job_id)
        assert state == "ok"
        j2_dir = j2.media.temp_dir
        assert j2_dir.exists()

        j4 = manager.create_job("https://youtube.com/watch?v=4", "best", cfg)
        await j4.task
        assert manager.job_count == 3
        assert manager.get_status(j1.job_id) is not None
        assert manager.get_status(j2.job_id) is None
        assert not j2_dir.exists()

        # Verify TTL cleanup removes non-streaming expired jobs & preserves streaming job
        j3.updated_at = time.time() - 2000
        j4.updated_at = time.time() - 2000
        removed = manager.cleanup_expired_jobs(ttl_seconds=900)
        assert removed == 2
        assert manager.job_count == 1
        assert manager.get_status(j1.job_id) is not None

        manager.finalize_streamed_job(j1.job_id, j1.media.temp_dir)
        assert manager.job_count == 0

    asyncio.run(run_capacity_test())


def test_head_root_and_health_return_200() -> None:
    with TestClient(app) as client:
        res_root = client.head("/")
        assert res_root.status_code == 200

        res_health = client.head("/health")
        assert res_health.status_code == 200


def test_direct_proxy_ssrf_redirect_blocked_and_cross_origin_cookie_stripped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))

    # 1. Redirect to metadata IP must return 400 INVALID_URL and NOT fall back to yt-dlp
    ytdlp_called = False

    def fail_if_ytdlp_called(*args: Any, **kwargs: Any) -> Any:
        nonlocal ytdlp_called
        ytdlp_called = True
        raise AssertionError("yt-dlp fallback must not execute on SSRF redirect")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", fail_if_ytdlp_called)

    downloader._set_cached_extract_info(
        "https://www.tiktok.com/@u/video/ssrf_redir",
        {
            "id": "ssrf_redir",
            "title": "SSRF Redirect",
            "extractor_key": "TikTok",
            "http_headers": {
                "User-Agent": "ClipVault/1.0",
                "Cookie": "session=secret",
            },
            "formats": [
                {
                    "format_id": "h264",
                    "url": "https://cdn1.tiktok.example.com/start.mp4",
                    "ext": "mp4",
                    "protocol": "https",
                    "vcodec": "avc1",
                    "acodec": "mp4a",
                    "width": 1080,
                    "height": 1920,
                }
            ],
        },
    )

    class _MockRedirectResp:
        def __init__(self, status_code: int, headers: dict[str, str], body: bytes = b"") -> None:
            self.status_code = status_code
            self.headers = httpx.Headers(headers)
            self._body = body

        async def aiter_bytes(self, chunk_size: int = 65536):
            if self._body:
                yield self._body

        async def aclose(self) -> None:
            return None

    async def fake_send_ssrf(
        self: httpx.AsyncClient, request: httpx.Request, *, stream: bool = False, **kwargs: Any
    ) -> Any:
        return _MockRedirectResp(
            302,
            {"Location": "http://169.254.169.254/latest/meta-data/"},
        )

    monkeypatch.setattr(httpx.AsyncClient, "send", fake_send_ssrf)

    with TestClient(app) as client:
        res_ssrf = client.post(
            "/api/v1/download",
            json={"url": "https://www.tiktok.com/@u/video/ssrf_redir", "format_id": "best"},
        )
    assert res_ssrf.status_code == 400
    assert res_ssrf.json()["error_code"] == "INVALID_URL"
    assert ytdlp_called is False

    # 2. Same-origin relative redirect keeps Cookie; cross-origin redirect strips Cookie/Authorization
    seen_hops: list[tuple[str, dict[str, str]]] = []
    payload = b"SAFE_REDIRECT_MP4" * 100

    async def fake_send_hops(
        self: httpx.AsyncClient, request: httpx.Request, *, stream: bool = False, **kwargs: Any
    ) -> Any:
        seen_hops.append((str(request.url), dict(request.headers)))
        if len(seen_hops) == 1:
            return _MockRedirectResp(302, {"Location": "/same-origin.mp4"})
        if len(seen_hops) == 2:
            return _MockRedirectResp(307, {"Location": "https://cdn2.other.example.com/final.mp4"})
        return _MockRedirectResp(200, {"content-length": str(len(payload))}, body=payload)

    monkeypatch.setattr(httpx.AsyncClient, "send", fake_send_hops)
    downloader._set_cached_extract_info(
        "https://www.tiktok.com/@u/video/safe_redir",
        {
            "id": "safe_redir",
            "title": "Safe Redirect",
            "extractor_key": "TikTok",
            "http_headers": {"User-Agent": "ClipVault/1.0", "Cookie": "sid=abc"},
            "formats": [
                {
                    "format_id": "h264",
                    "url": "https://cdn1.tiktok.example.com/init.mp4",
                    "ext": "mp4",
                    "protocol": "https",
                    "vcodec": "avc1",
                    "acodec": "mp4a",
                    "width": 1080,
                    "height": 1920,
                }
            ],
        },
    )

    with TestClient(app) as client:
        res_ok = client.post(
            "/api/v1/download",
            json={"url": "https://www.tiktok.com/@u/video/safe_redir", "format_id": "best"},
        )
    assert res_ok.status_code == 200
    assert res_ok.content == payload
    assert len(seen_hops) == 3
    assert seen_hops[0][0] == "https://cdn1.tiktok.example.com/init.mp4"
    assert seen_hops[0][1].get("cookie") == "sid=abc"
    # Same-origin relative redirect resolved and kept Cookie
    assert seen_hops[1][0] == "https://cdn1.tiktok.example.com/same-origin.mp4"
    assert seen_hops[1][1].get("cookie") == "sid=abc"
    # Cross-origin redirect stripped Cookie while keeping User-Agent
    assert seen_hops[2][0] == "https://cdn2.other.example.com/final.mp4"
    assert "cookie" not in seen_hops[2][1]
    assert seen_hops[2][1].get("user-agent") == "ClipVault/1.0"


def test_direct_proxy_enforces_max_filesize_cap(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))
    monkeypatch.setenv("MAX_FILESIZE_MB", "1")  # 1 MB limit

    downloader._set_cached_extract_info(
        "https://www.tiktok.com/@u/video/oversize",
        {
            "id": "oversize",
            "title": "Oversize",
            "extractor_key": "TikTok",
            "formats": [
                {
                    "format_id": "h264",
                    "url": "https://cdn.tiktok.example.com/oversize.mp4",
                    "ext": "mp4",
                    "protocol": "https",
                    "vcodec": "avc1",
                    "acodec": "mp4a",
                    "width": 1080,
                    "height": 1920,
                }
            ],
        },
    )

    class _OversizeHeaderResp:
        status_code = 200
        headers = httpx.Headers({"content-length": str(2 * 1024 * 1024)})
        closed = False

        async def aiter_bytes(self, chunk_size: int = 65536):
            yield b"should_not_stream"

        async def aclose(self) -> None:
            self.closed = True

    async def fake_send_oversize(
        self: httpx.AsyncClient, request: httpx.Request, *, stream: bool = False, **kwargs: Any
    ) -> Any:
        return _OversizeHeaderResp()

    monkeypatch.setattr(httpx.AsyncClient, "send", fake_send_oversize)

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/download",
            json={"url": "https://www.tiktok.com/@u/video/oversize", "format_id": "best"},
        )
    assert res.status_code == 400
    assert res.json()["error_code"] == "DOWNLOAD_FAILED"


def test_resolve_safe_redirects_retries_405_and_501_with_range_get(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_public_dns(monkeypatch)

    seen_methods: list[tuple[str, str, dict[str, str]]] = []

    async def fake_head_405(
        self: httpx.AsyncClient, url: str, *args: Any, **kwargs: Any
    ) -> httpx.Response:
        seen_methods.append(("HEAD", url, {}))
        return httpx.Response(405, request=httpx.Request("HEAD", url))

    class _FakeStreamCtx:
        def __init__(self, resp: httpx.Response) -> None:
            self._resp = resp

        async def __aenter__(self) -> httpx.Response:
            return self._resp

        async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
            return False

    def fake_stream(
        self: httpx.AsyncClient, method: str, url: str, *, headers: dict[str, str] | None = None, **kwargs: Any
    ) -> _FakeStreamCtx:
        seen_methods.append((method, url, dict(headers or {})))
        if "start" in url:
            return _FakeStreamCtx(
                httpx.Response(
                    302,
                    headers={"Location": "https://cdn.example.com/final"},
                    request=httpx.Request(method, url),
                )
            )
        return _FakeStreamCtx(httpx.Response(200, request=httpx.Request(method, url)))

    monkeypatch.setattr(httpx.AsyncClient, "head", fake_head_405)
    monkeypatch.setattr(httpx.AsyncClient, "stream", fake_stream)

    resolved = asyncio.run(security.resolve_safe_redirects("https://short.example.com/start"))
    assert resolved == "https://cdn.example.com/final"
    assert seen_methods[0][0] == "HEAD"
    assert seen_methods[1] == ("GET", "https://short.example.com/start", {"Range": "bytes=0-0"})
    assert seen_methods[2][0] == "HEAD"
    assert seen_methods[3] == ("GET", "https://cdn.example.com/final", {"Range": "bytes=0-0"})


def test_rate_limit_antispoofing_rightmost_xff_and_cf_connecting_ip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_EXTRACT_PER_MIN", "2")
    monkeypatch.setenv("TRUST_CLOUDFLARE_HEADERS", "false")

    with TestClient(app) as client:
        # Attacker rotates spoofed leftmost IP in XFF, while proxy appends true public IP 1.2.3.4 + private 10.0.0.1
        for idx in range(2):
            res = client.post(
                "/api/v1/extract",
                json={"url": "https://www.tiktok.com/@u/video/1"},
                headers={"X-Forwarded-For": f"8.8.8.{idx + 1}, 1.2.3.4, 10.0.0.1"},
            )
            assert res.status_code == 200

        # 3rd request with different spoofed leftmost IP still resolves to 1.2.3.4 -> 429!
        blocked = client.post(
            "/api/v1/extract",
            json={"url": "https://www.tiktok.com/@u/video/1"},
            headers={"X-Forwarded-For": "9.9.9.9, 1.2.3.4, 10.0.0.2"},
        )
        assert blocked.status_code == 429
        assert blocked.json()["error_code"] == "RATE_LIMITED"

        # By default (TRUST_CLOUDFLARE_HEADERS=false), spoofed CF-Connecting-IP cannot bypass rate limit
        spoofed_cf = client.post(
            "/api/v1/extract",
            json={"url": "https://www.tiktok.com/@u/video/1"},
            headers={
                "CF-Connecting-IP": "1.0.0.1",
                "X-Forwarded-For": "1.2.3.4",
            },
        )
        assert spoofed_cf.status_code == 429

        # Trusted reverse-proxy X-Real-IP is honored when set
        for _ in range(2):
            real_ip_ok = client.post(
                "/api/v1/extract",
                json={"url": "https://www.tiktok.com/@u/video/1"},
                headers={
                    "X-Real-IP": "1.1.1.1",
                    "X-Forwarded-For": "1.2.3.4",
                },
            )
            assert real_ip_ok.status_code == 200

        real_ip_blocked = client.post(
            "/api/v1/extract",
            json={"url": "https://www.tiktok.com/@u/video/1"},
            headers={
                "X-Real-IP": "1.1.1.1",
                "X-Forwarded-For": "8.8.4.4",
            },
        )
        assert real_ip_blocked.status_code == 429

    # When TRUST_CLOUDFLARE_HEADERS=true, CF-Connecting-IP takes priority
    monkeypatch.setenv("TRUST_CLOUDFLARE_HEADERS", "true")
    with TestClient(app) as client:
        for _ in range(2):
            cf_ok = client.post(
                "/api/v1/extract",
                json={"url": "https://www.tiktok.com/@u/video/1"},
                headers={
                    "CF-Connecting-IP": "1.0.0.1",
                    "X-Forwarded-For": "1.2.3.4",
                },
            )
            assert cf_ok.status_code == 200

        cf_blocked = client.post(
            "/api/v1/extract",
            json={"url": "https://www.tiktok.com/@u/video/1"},
            headers={
                "CF-Connecting-IP": "1.0.0.1",
                "X-Forwarded-For": "8.8.4.4",
            },
        )
        assert cf_blocked.status_code == 429


def test_portrait_1080x1920_format_selector_and_best_no_dash_downgrade(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: True)
    cfg = Settings(tmp_base_dir=tmp_path)

    opts_1080 = downloader._build_download_opts(tmp_path, "best_1080", cfg, None, None)
    opts_best = downloader._build_download_opts(tmp_path, "best", cfg, None, None)

    for fmt_str in (opts_1080["format"], opts_best["format"]):
        assert "[height<=1080]" in fmt_str
        assert "[width<=1080]" in fmt_str

    # Verify with real yt_dlp.YoutubeDL.build_format_selector on portrait 1080x1920 + 720x1280 + 4K 2160x3840
    ydl = downloader.yt_dlp.YoutubeDL({"quiet": True})
    formats = [
        {
            "format_id": "720_portrait",
            "url": "https://cdn.example.com/720.mp4",
            "ext": "mp4",
            "vcodec": "avc1",
            "acodec": "none",
            "width": 720,
            "height": 1280,
            "tbr": 1500,
        },
        {
            "format_id": "1080_portrait",
            "url": "https://cdn.example.com/1080.mp4",
            "ext": "mp4",
            "vcodec": "avc1",
            "acodec": "none",
            "width": 1080,
            "height": 1920,
            "tbr": 3000,
        },
        {
            "format_id": "4k_portrait",
            "url": "https://cdn.example.com/4k.mp4",
            "ext": "mp4",
            "vcodec": "avc1",
            "acodec": "none",
            "width": 2160,
            "height": 3840,
            "tbr": 9000,
        },
        {
            "format_id": "audio_m4a",
            "url": "https://cdn.example.com/audio.m4a",
            "ext": "m4a",
            "vcodec": "none",
            "acodec": "mp4a",
            "abr": 128,
        },
    ]
    info = {"formats": formats}
    ydl.sort_formats(info)
    selected = list(ydl.build_format_selector(opts_1080["format"])(info))
    assert [f["format_id"] for f in selected] == ["1080_portrait+audio_m4a"]

    # Also verify _select_direct_mp4_format for format_id="best" never downgrades 1080p DASH to 720p progressive
    dash_vs_prog = {
        "id": "no_downgrade",
        "formats": [
            {
                "url": "https://cdn.example.com/720p.mp4",
                "ext": "mp4",
                "protocol": "https",
                "vcodec": "avc1",
                "acodec": "mp4a",
                "width": 1280,
                "height": 720,
            },
            {
                "url": "https://cdn.example.com/1080p_dash.mp4",
                "ext": "mp4",
                "protocol": "https",
                "vcodec": "avc1",
                "acodec": "none",
                "width": 1920,
                "height": 1080,
            },
            {
                "url": "https://cdn.example.com/audio.m4a",
                "ext": "m4a",
                "protocol": "https",
                "vcodec": "none",
                "acodec": "mp4a",
            },
        ],
    }
    assert downloader._select_direct_mp4_format(dash_vs_prog, "best", cfg) is None


def test_concurrent_job_file_returns_409_and_single_cleanup(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))

    job_dir = tmp_path / "job_race"
    job_dir.mkdir()
    media_file = job_dir / "clip.mp4"
    media_file.write_bytes(b"R" * (64 * 1024 * 2))
    media = downloader.DownloadedMedia(
        file_path=media_file,
        temp_dir=job_dir,
        filename="clip.mp4",
        content_type="video/mp4",
        title="Race Test",
        platform="youtube",
        ext="mp4",
        filesize=media_file.stat().st_size,
    )

    from app.jobs import JobRecord

    rec = JobRecord(
        job_id="racejob123",
        url="https://youtube.com/watch?v=race",
        format_id="best",
        status="ready",
        stage="ready",
        percent=100.0,
        media=media,
    )
    with job_manager._lock:
        job_manager._jobs[rec.job_id] = rec

    finalize_calls = 0
    orig_finalize = job_manager.finalize_streamed_job

    def counting_finalize(job_id: str, temp_dir: Path) -> None:
        nonlocal finalize_calls
        finalize_calls += 1
        orig_finalize(job_id, temp_dir)

    monkeypatch.setattr(job_manager, "finalize_streamed_job", counting_finalize)

    # First caller acquires streaming lock
    state1, acquired_media = job_manager.acquire_file_for_streaming("racejob123")
    assert state1 == "ok"
    assert acquired_media is not None

    # Second concurrent caller via HTTP gets 409 JOB_NOT_READY, then after releasing lock streams cleanly once
    with TestClient(app) as client:
        res_race = client.get("/api/v1/jobs/racejob123/file")
        assert res_race.status_code == 409
        assert res_race.json()["error_code"] == "JOB_NOT_READY"

        with job_manager._lock:
            job_manager._jobs["racejob123"].streaming = False

        res_ok = client.get("/api/v1/jobs/racejob123/file")
        assert res_ok.status_code == 200
        assert len(res_ok.content) == 64 * 1024 * 2

    assert finalize_calls == 1
    assert not job_dir.exists()


def test_ffmpeg_failure_on_webm_raises_media_error_and_cancel_terminates_popen(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    webm_file = tmp_path / "video.webm"
    webm_file.write_bytes(b"WEBM_DATA")

    class _FailingPopen:
        returncode = 1

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def poll(self) -> int:
            return self.returncode

        def terminate(self) -> None:
            pass

        def kill(self) -> None:
            pass

        def wait(self, timeout: float | None = None) -> int:
            return self.returncode

    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: True)
    monkeypatch.setattr(downloader, "_probe_codecs", lambda _p: ("vp9", "opus"))
    monkeypatch.setattr(downloader.subprocess, "Popen", _FailingPopen)

    with pytest.raises(downloader.MediaError) as exc_info:
        downloader._ensure_ios_compatible_mp4(webm_file, tmp_path)
    assert exc_info.value.error_code == "DOWNLOAD_FAILED"
    assert exc_info.value.status_code == 502

    # Cancellation during ffmpeg terminates subprocess and raises DownloadCancelledError
    terminated = False
    cancel_evt = threading.Event()
    cancel_evt.set()

    class _RunningPopen:
        returncode = None

        def __init__(self, cmd: list[str], *args: Any, **kwargs: Any) -> None:
            Path(cmd[-1]).write_bytes(b"partial")

        def poll(self) -> int | None:
            return None

        def terminate(self) -> None:
            nonlocal terminated
            terminated = True

        def kill(self) -> None:
            pass

        def wait(self, timeout: float | None = None) -> int:
            return -15

    monkeypatch.setattr(downloader.subprocess, "Popen", _RunningPopen)
    with pytest.raises(downloader.DownloadCancelledError):
        downloader._ensure_ios_compatible_mp4(webm_file, tmp_path, cancel_event=cancel_evt)
    assert terminated is True
    assert not (tmp_path / "video_ios.mp4").exists()


def test_download_media_cancellation_waits_for_worker_before_releasing_semaphore(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    worker_started = threading.Event()
    allow_worker_exit = threading.Event()
    worker_exited = threading.Event()

    def slow_blocking_worker(*args: Any, **kwargs: Any) -> downloader.DownloadedMedia:
        cancel_ev: threading.Event = args[5]
        worker_started.set()
        while not cancel_ev.is_set():
            time.sleep(0.01)
        allow_worker_exit.wait(timeout=2.0)
        worker_exited.set()
        raise downloader.DownloadCancelledError("cancelled in thread")

    monkeypatch.setattr(downloader, "_run_ytdlp_download", slow_blocking_worker)

    async def run_cancel_race() -> None:
        cfg = Settings(tmp_base_dir=tmp_path, max_concurrent_downloads=1, download_semaphore_timeout=0.05)
        sem = downloader.get_download_semaphore(1)
        task = asyncio.create_task(downloader.download_media("https://vimeo.com/1", "best", settings=cfg))

        while not worker_started.is_set():
            await asyncio.sleep(0.005)

        task.cancel()
        await asyncio.sleep(0.03)
        # Worker has not finished yet -> semaphore MUST still be locked!
        assert not task.done()
        assert sem.locked() is True

        allow_worker_exit.set()
        with pytest.raises(asyncio.CancelledError):
            await task

        assert worker_exited.is_set() is True
        assert sem.locked() is False
        assert list(tmp_path.iterdir()) == []

    asyncio.run(run_cancel_race())


def test_extract_cache_slims_heavy_keys_and_tightened_bot_markers() -> None:
    downloader._set_cached_extract_info(
        "https://example.com/heavy",
        {
            "id": "h1",
            "title": "Heavy Video",
            "formats": [],
            "automatic_captions": {"en": [{"url": "huge"}]},
            "subtitles": {"en": []},
            "heatmap": [{"value": 1}],
            "chapters": [{"title": "c1"}],
            "comments": [{"text": "spam"}],
            "thumbnails": [{"url": "t1"}],
            "requested_subtitles": {},
            "storyboards": [{}],
        },
    )
    cached = downloader._get_cached_extract_info("https://example.com/heavy")
    assert cached is not None
    assert cached["id"] == "h1"
    for heavy_key in (
        "automatic_captions",
        "subtitles",
        "heatmap",
        "chapters",
        "comments",
        "thumbnails",
        "requested_subtitles",
        "storyboards",
    ):
        assert heavy_key not in cached

    # Bare "cookies" or "429" inside an unrelated error must NOT trigger BOT_CHECK
    err_generic = downloader._map_ytdlp_error(Exception("Video 429123: baking cookies tutorial failed"))
    assert err_generic.error_code == "EXTRACTION_FAILED"

    err_rate = downloader._map_ytdlp_error(Exception("HTTP Error 429: Too Many Requests"))
    assert err_rate.error_code == "BOT_CHECK"

    err_cookies = downloader._map_ytdlp_error(Exception("Sign in required. Use --cookies-from-browser"))
    assert err_cookies.error_code == "BOT_CHECK"


def test_ready_job_300s_ttl_and_extract_semaphore_concurrency(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from app.jobs import JobRecord

    manager = JobManager(max_stored_jobs=10)
    ready_dir = tmp_path / "ready_350s"
    ready_dir.mkdir()
    ready_file = ready_dir / "v.mp4"
    ready_file.write_bytes(b"123")
    ready_media = downloader.DownloadedMedia(
        file_path=ready_file,
        temp_dir=ready_dir,
        filename="v.mp4",
        content_type="video/mp4",
        title="Ready",
        platform="vimeo",
        ext="mp4",
        filesize=3,
    )
    now = time.time()
    rec_ready = JobRecord(
        job_id="ready_old",
        url="https://vimeo.com/1",
        format_id="best",
        status="ready",
        stage="ready",
        media=ready_media,
        updated_at=now - 350,
    )
    rec_active = JobRecord(
        job_id="active_350s",
        url="https://vimeo.com/2",
        format_id="best",
        status="downloading",
        stage="downloading",
        updated_at=now - 350,
    )
    with manager._lock:
        manager._jobs[rec_ready.job_id] = rec_ready
        manager._jobs[rec_active.job_id] = rec_active

    removed = manager.cleanup_expired_jobs(ttl_seconds=900)
    assert removed == 1
    assert manager.get_status("ready_old") is None
    assert manager.get_status("active_350s") is not None
    assert not ready_dir.exists()

    # Verify _extract_semaphore bounds concurrent _run_ytdlp_extract calls to 2
    active_extracts = 0
    max_concurrent_extracts = 0
    lock = threading.Lock()

    def slow_extract(url: str, settings: Settings) -> dict[str, Any]:
        nonlocal active_extracts, max_concurrent_extracts
        with lock:
            active_extracts += 1
            max_concurrent_extracts = max(max_concurrent_extracts, active_extracts)
        time.sleep(0.05)
        with lock:
            active_extracts -= 1
        return {
            "id": url.rsplit("/", 1)[-1],
            "title": "Concurrent",
            "duration": 10,
            "extractor_key": "Vimeo",
            "formats": [],
        }

    monkeypatch.setattr(downloader, "_run_ytdlp_extract", slow_extract)

    async def run_concurrent_extracts() -> None:
        cfg = Settings(tmp_base_dir=tmp_path)
        await asyncio.gather(
            downloader.extract_info("https://vimeo.com/101", cfg),
            downloader.extract_info("https://vimeo.com/102", cfg),
            downloader.extract_info("https://vimeo.com/103", cfg),
            downloader.extract_info("https://vimeo.com/104", cfg),
        )

    asyncio.run(run_concurrent_extracts())
    assert max_concurrent_extracts == 2


def test_keep_alive_target_normalization_and_background_ping(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from app.main import _build_keep_alive_target

    assert (
        _build_keep_alive_target("https://clipvault-api-aq3o.onrender.com")
        == "https://clipvault-api-aq3o.onrender.com/health"
    )
    assert (
        _build_keep_alive_target("https://clipvault-api-aq3o.onrender.com/")
        == "https://clipvault-api-aq3o.onrender.com/health"
    )
    assert (
        _build_keep_alive_target("https://clipvault-api-aq3o.onrender.com/health")
        == "https://clipvault-api-aq3o.onrender.com/health"
    )
    assert _build_keep_alive_target("ftp://example.com") is None
    assert _build_keep_alive_target("   ") is None
    assert _build_keep_alive_target(None) is None

    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://clipvault-api-aq3o.onrender.com")
    monkeypatch.setenv("KEEP_ALIVE_ENABLED", "true")
    monkeypatch.setenv("KEEP_ALIVE_INTERVAL_SECONDS", "0.02")

    pinged_urls: list[str] = []

    async def fake_get(
        self: httpx.AsyncClient, url: str, *args: Any, **kwargs: Any
    ) -> httpx.Response:
        pinged_urls.append(url)
        return httpx.Response(200, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    test_app = create_app()
    with TestClient(test_app) as client:
        assert client.get("/health").status_code == 200
        deadline = time.monotonic() + 1.0
        while not pinged_urls and time.monotonic() < deadline:
            time.sleep(0.02)

    assert len(pinged_urls) >= 1
    assert pinged_urls[0] == "https://clipvault-api-aq3o.onrender.com/health"

    # Disabled flag suppresses background keep-alive pings
    pinged_urls.clear()
    monkeypatch.setenv("KEEP_ALIVE_ENABLED", "false")
    disabled_app = create_app()
    with TestClient(disabled_app) as client:
        assert client.get("/health").status_code == 200
        time.sleep(0.06)
    assert pinged_urls == []


def test_web_pwa_routes_and_content_negotiation() -> None:
    with TestClient(app) as client:
        # API clients (default Accept: */*) still get RootResponse JSON
        api_root = client.get("/")
        assert api_root.status_code == 200
        assert api_root.json()["service"] == "clipvault-api"

        # Browsers (Accept: text/html) get the ClipVault PWA
        browser_root = client.get("/", headers={"Accept": "text/html,application/xhtml+xml"})
        assert browser_root.status_code == 200
        assert "text/html" in browser_root.headers["content-type"]
        assert "ClipVault" in browser_root.text
        assert "/manifest.webmanifest" in browser_root.text

        # Direct /app route always returns HTML
        app_page = client.get("/app")
        assert app_page.status_code == 200
        assert "text/html" in app_page.headers["content-type"]
        assert "apple-mobile-web-app-capable" in app_page.text

        # Manifest, service worker, and PWA icons
        manifest = client.get("/manifest.webmanifest")
        assert manifest.status_code == 200
        assert manifest.json()["short_name"] == "ClipVault"

        sw = client.get("/sw.js")
        assert sw.status_code == 200
        assert "javascript" in sw.headers["content-type"]

        for icon_path in (
            "/apple-touch-icon.png",
            "/icon-192.png",
            "/icon-512.png",
            "/favicon.png",
        ):
            icon_res = client.get(icon_path)
            assert icon_res.status_code == 200
            assert icon_res.headers["content-type"] == "image/png"
            assert icon_res.content.startswith(b"\x89PNG")

        # Content negotiation caching + strict CSP (no unsafe-inline) + security headers
        assert "Accept" in api_root.headers.get("vary", "")
        assert "Accept" in browser_root.headers.get("vary", "")
        csp = browser_root.headers.get("content-security-policy", "")
        assert "default-src 'self'" in csp
        assert "script-src 'self'" in csp
        assert "style-src 'self'" in csp
        assert "unsafe-inline" not in csp
        assert "camera=()" in app_page.headers.get("permissions-policy", "")
        assert browser_root.headers.get("cross-origin-opener-policy") == "same-origin"

        # Split CSS & JS assets + Web Share Target manifest
        css_res = client.get("/styles.css")
        assert css_res.status_code == 200
        assert "text/css" in css_res.headers["content-type"]

        js_res = client.get("/app.js")
        assert js_res.status_code == 200
        assert "javascript" in js_res.headers["content-type"]

        assert manifest.json().get("share_target", {}).get("action") == "/app"

        # SEO routes & Open Graph metadata
        robots = client.get("/robots.txt")
        assert robots.status_code == 200
        assert "Disallow: /api/" in robots.text
        assert "Sitemap: https://clipvault-go.duckdns.org/sitemap.xml" in robots.text

        sitemap = client.get("/sitemap.xml")
        assert sitemap.status_code == 200
        assert "xml" in sitemap.headers["content-type"]
        assert "<loc>https://clipvault-go.duckdns.org/</loc>" in sitemap.text
        assert 'rel="canonical"' in browser_root.text
        assert 'property="og:title"' in browser_root.text
        assert 'https://t.me/Sto1xx' in browser_root.text


def test_oversized_request_body_rejected_with_413() -> None:
    with TestClient(app) as client:
        huge_payload = "x" * 70_000
        res = client.post(
            "/api/v1/extract",
            content=huge_payload,
            headers={"Content-Type": "application/json"},
        )
        assert res.status_code == 413
        assert res.json()["error_code"] == "INVALID_URL"


def test_live_stream_rejected_and_playlist_items_capped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    cfg = Settings(tmp_base_dir=tmp_path)

    # playlist_items must be capped to "1" on download opts and extract opts
    download_opts = downloader._build_download_opts(tmp_path, "best", cfg, None, None)
    assert download_opts.get("playlist_items") == "1"

    captured_extract_opts: list[dict[str, Any]] = []

    class _LiveStreamYDL:
        def __init__(self, opts: dict[str, Any]) -> None:
            self.opts = opts
            captured_extract_opts.append(opts)

        def __enter__(self) -> "_LiveStreamYDL":
            return self

        def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
            return False

        def extract_info(self, url: str, download: bool = False) -> dict[str, Any]:
            return {
                "id": "live123",
                "title": "Live Now",
                "is_live": True,
                "live_status": "is_live",
                "formats": [],
            }

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _LiveStreamYDL)
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/extract",
            json={"url": "https://www.youtube.com/watch?v=live1234567"},
        )
        assert res.status_code == 400
        assert res.json()["error_code"] == "UNSUPPORTED_URL"
    assert captured_extract_opts
    assert captured_extract_opts[0].get("playlist_items") == "1"


def test_head_job_file_is_non_destructive(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))

    job_dir = tmp_path / "head_probe_job"
    job_dir.mkdir(parents=True, exist_ok=True)
    media_file = job_dir / "video.mp4"
    media_bytes = b"\x00\x00\x00\x18ftypmp42testpayload"
    media_file.write_bytes(media_bytes)

    from app.jobs import JobRecord
    from app.main import job_manager

    rec = JobRecord(
        job_id="headprobe123",
        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        format_id="best",
        status="ready",
        stage="ready",
        percent=100.0,
        media=downloader.DownloadedMedia(
            file_path=media_file,
            temp_dir=job_dir,
            ext="mp4",
            content_type="video/mp4",
            title="Probe Video",
            platform="youtube",
            filename="probe.mp4",
            filesize=len(media_bytes),
        ),
    )

    with TestClient(app) as client:
        with job_manager._lock:
            job_manager._jobs[rec.job_id] = rec

        # HEAD probes should not delete or consume the file
        head_res = client.head(f"/api/v1/jobs/{rec.job_id}/file")
        assert head_res.status_code == 200
        assert head_res.headers.get("content-length") == str(len(media_bytes))
        assert media_file.exists()

        # Subsequent GET succeeds and streams the full bytes
        get_res = client.get(f"/api/v1/jobs/{rec.job_id}/file")
        assert get_res.status_code == 200
        assert get_res.content == media_bytes


def test_cleanup_expired_temp_dirs_respects_protected_dirs(tmp_path: Path) -> None:
    active_dir = tmp_path / "active_job_dir"
    stale_dir = tmp_path / "stale_job_dir"
    active_dir.mkdir()
    stale_dir.mkdir()

    old_ts = time.time() - 7200
    os.utime(active_dir, (old_ts, old_ts))
    os.utime(stale_dir, (old_ts, old_ts))

    removed = downloader.cleanup_expired_temp_dirs(
        tmp_path,
        ttl_seconds=60,
        protected_dirs={active_dir.resolve()},
    )
    assert removed == 1
    assert active_dir.exists()
    assert not stale_dir.exists()


def test_validate_strict_url_and_redirect_loop_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_public_dns(monkeypatch)

    with pytest.raises(security.UrlValidationError):
        asyncio.run(security.validate_strict_url("check this https://cdn.example.com/video.mp4"))

    assert (
        asyncio.run(security.validate_strict_url("https://cdn.example.com/video.mp4"))
        == "https://cdn.example.com/video.mp4"
    )

    async def fake_infinite_redirect(
        self: httpx.AsyncClient, url: str, *args: Any, **kwargs: Any
    ) -> httpx.Response:
        return httpx.Response(
            302,
            headers={"Location": "https://cdn.example.com/next"},
            request=httpx.Request("HEAD", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "head", fake_infinite_redirect)
    with pytest.raises(security.UrlValidationError):
        asyncio.run(security.resolve_safe_redirects("https://cdn.example.com/start", max_hops=2))


def test_daily_download_quota_and_quota_endpoint(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_DOWNLOAD_PER_MIN", "10")
    monkeypatch.setenv("RATE_LIMIT_DOWNLOAD_PER_DAY", "2")

    with TestClient(app) as client:
        q0 = client.get("/api/v1/quota", headers={"X-Real-IP": "1.2.3.4"})
        assert q0.status_code == 200
        assert q0.headers.get("x-robots-tag") == "noindex, nofollow"
        assert q0.json()["downloads_limit_per_day"] == 2
        assert q0.json()["downloads_remaining_today"] == 2

        for _ in range(2):
            res = client.post(
                "/api/v1/jobs",
                json={"url": "https://www.tiktok.com/@u/video/1", "format_id": "best"},
                headers={"X-Real-IP": "1.2.3.4"},
            )
            assert res.status_code == 200

        q_after = client.get("/api/v1/quota", headers={"X-Real-IP": "1.2.3.4"})
        assert q_after.json()["downloads_remaining_today"] == 0

        blocked = client.post(
            "/api/v1/jobs",
            json={"url": "https://www.tiktok.com/@u/video/1", "format_id": "best"},
            headers={"X-Real-IP": "1.2.3.4"},
        )
        assert blocked.status_code == 429
        assert blocked.json()["error_code"] == "RATE_LIMITED"
        assert "суточн" in blocked.json()["detail"].lower()

        # Different IP still has its own full daily quota
        other = client.get("/api/v1/quota", headers={"X-Real-IP": "8.8.8.8"})
        assert other.json()["downloads_remaining_today"] == 2


def test_job_owner_ip_isolation_and_signed_token_handoff(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_public_dns(monkeypatch)
    monkeypatch.setenv("TMP_BASE_DIR", str(tmp_path))

    job_dir = tmp_path / "owned_job"
    job_dir.mkdir(parents=True, exist_ok=True)
    media_file = job_dir / "video.mp4"
    media_bytes = b"\x00\x00\x00\x18ftypmp42isolated"
    media_file.write_bytes(media_bytes)

    from app.jobs import JobRecord

    rec = JobRecord(
        job_id="ownedjob123",
        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        format_id="best",
        status="ready",
        stage="ready",
        percent=100.0,
        owner_ip="1.2.3.4",
        media=downloader.DownloadedMedia(
            file_path=media_file,
            temp_dir=job_dir,
            ext="mp4",
            content_type="video/mp4",
            title="Private Job",
            platform="youtube",
            filename="private.mp4",
            filesize=len(media_bytes),
        ),
    )

    with TestClient(app) as client:
        with job_manager._lock:
            job_manager._jobs[rec.job_id] = rec

        # Different IP without token cannot inspect, probe, download, or cancel
        assert client.get(f"/api/v1/jobs/{rec.job_id}", headers={"X-Real-IP": "9.9.9.9"}).status_code == 404
        assert client.head(f"/api/v1/jobs/{rec.job_id}/file", headers={"X-Real-IP": "9.9.9.9"}).status_code == 404
        assert client.get(f"/api/v1/jobs/{rec.job_id}/file", headers={"X-Real-IP": "9.9.9.9"}).status_code == 404
        assert client.delete(f"/api/v1/jobs/{rec.job_id}", headers={"X-Real-IP": "9.9.9.9"}).status_code == 404
        assert media_file.exists()

        # Owner IP succeeds without token (backward compatible with native iOS app)
        owner_status = client.get(f"/api/v1/jobs/{rec.job_id}", headers={"X-Real-IP": "1.2.3.4"})
        assert owner_status.status_code == 200
        token = owner_status.json()["download_token"]
        assert token

        # Mobile Wi-Fi -> 4G IP handoff succeeds when valid token is supplied
        handoff_head = client.head(
            f"/api/v1/jobs/{rec.job_id}/file?token={token}",
            headers={"X-Real-IP": "9.9.9.9"},
        )
        assert handoff_head.status_code == 200
        handoff_get = client.get(
            f"/api/v1/jobs/{rec.job_id}/file?token={token}",
            headers={"X-Real-IP": "9.9.9.9"},
        )
        assert handoff_get.status_code == 200
        assert handoff_get.content == media_bytes


def test_tiktok_india_geoblock_redirect_preserved_and_tikwm_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_public_dns(monkeypatch)

    # 1. resolve_safe_redirects preserves TikTok video URL instead of rewriting to /in/about
    async def fake_tiktok_geoblock_head(
        self: httpx.AsyncClient, url: str, *args: Any, **kwargs: Any
    ) -> httpx.Response:
        return httpx.Response(
            302,
            headers={"Location": "https://www.tiktok.com/in/about"},
            request=httpx.Request("HEAD", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "head", fake_tiktok_geoblock_head)
    original_url = "https://www.tiktok.com/@tiktok/video/7106594312292453675"
    resolved = asyncio.run(security.resolve_safe_redirects(original_url))
    assert resolved == original_url

    # 2. When yt-dlp fails on TikTok, _extract_tiktok_via_tikwm fallback returns playable formats
    _DummyYDL.side_effects = [downloader.yt_dlp.utils.DownloadError("Unexpected response from webpage request")]
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _DummyYDL)
    monkeypatch.setattr(
        downloader,
        "_extract_tiktok_via_tikwm",
        lambda u: {
            "id": "7106594312292453675",
            "title": "TikTok Frog Clip",
            "uploader": "tiktok",
            "duration": 24,
            "thumbnail": "https://cdn.tiktok.example.com/thumb.jpg",
            "webpage_url": u,
            "extractor_key": "TikTok",
            "_source": "tikwm",
            "formats": [
                {
                    "format_id": "tikwm_hd",
                    "url": "https://cdn.tiktok.example.com/hd.mp4",
                    "ext": "mp4",
                    "protocol": "https",
                    "vcodec": "h264",
                    "acodec": "aac",
                    "width": 1080,
                    "height": 1920,
                    "filesize": 3_000_000,
                }
            ],
        },
    )

    with TestClient(app) as client:
        res = client.post("/api/v1/extract", json={"url": original_url})
        assert res.status_code == 200
        body = res.json()
        assert body["platform"] == "tiktok"
        assert body["title"] == "TikTok Frog Clip"
        assert any(f["id"] == "best_1080" for f in body["formats"])
