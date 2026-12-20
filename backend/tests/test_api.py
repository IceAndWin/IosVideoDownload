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
from app.rate_limit import SlidingWindowRateLimiter, rate_limiter  # noqa: E402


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
        Exception("ERROR: Sign in to confirm you're not a bot"),
        Exception("ERROR: Temporary network glitch"),
        Exception("ERROR: Something unexpected happened"),
    ]

    with TestClient(app) as client:
        res_err = client.post("/api/v1/extract", json={"url": "https://www.youtube.com/watch?v=aO8X89Zrzq4"})

    assert res_err.status_code == 403
    assert res_err.json()["error_code"] == "GEO_BLOCKED"
    assert len(_DummyYDL.calls) == 4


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

    def fake_run(cmd: list[str], *args: Any, **kwargs: Any) -> Any:
        captured_cmds.append(cmd)
        Path(cmd[-1]).write_bytes(b"remuxed_faststart")
        return None

    monkeypatch.setattr(downloader, "is_ffmpeg_available", lambda: True)
    monkeypatch.setattr(downloader, "_probe_codecs", lambda _p: ("h264", "aac"))
    monkeypatch.setattr(downloader.subprocess, "run", fake_run)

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
    assert MAX_STORED_JOBS == 50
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
