"""Media extraction, iOS-compatible MP4 transcoding/remuxing, and temp cleanup."""

from __future__ import annotations

import asyncio
import base64
import binascii
import gc
import json
import logging
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx
import yt_dlp

from app.config import Settings, get_settings, is_ffmpeg_available, is_ffprobe_available
from app.schemas import ExtractResponse, PlatformId, VideoFormat
from app.security import (
    UrlValidationError,
    validate_safe_url,
    validate_strict_url,
    validate_strict_url_sync,
)

ALLOWED_FORMAT_IDS = frozenset({"best_1080", "best_720", "best_480", "best", "audio_mp3"})

_PLATFORM_NAMES: dict[PlatformId, str] = {
    "tiktok": "TikTok",
    "youtube": "YouTube",
    "instagram": "Instagram",
    "twitter": "X (Twitter)",
    "reddit": "Reddit",
    "vk": "VK",
    "vimeo": "Vimeo",
    "pinterest": "Pinterest",
    "twitch": "Twitch",
    "facebook": "Facebook",
    "other": "Другой сайт",
}

_DOMAIN_PLATFORM_MAP: tuple[tuple[tuple[str, ...], PlatformId], ...] = (
    (("tiktok.com", "vm.tiktok.com", "vt.tiktok.com"), "tiktok"),
    (("youtube.com", "youtu.be", "youtube-nocookie.com"), "youtube"),
    (("instagram.com", "instagr.am"), "instagram"),
    (("twitter.com", "x.com", "fxtwitter.com", "vxtwitter.com"), "twitter"),
    (("reddit.com", "redd.it", "v.redd.it"), "reddit"),
    (("vk.com", "vk.ru", "vkvideo.ru"), "vk"),
    (("vimeo.com", "player.vimeo.com"), "vimeo"),
    (("pinterest.com", "pin.it", "pinterest.ru"), "pinterest"),
    (("twitch.tv", "clips.twitch.tv"), "twitch"),
    (("facebook.com", "fb.watch", "fb.com"), "facebook"),
)

_YTDLP_LOG = logging.getLogger("uvicorn.error")


def _get_chrome_impersonate_target() -> Any | None:
    """Return yt-dlp Chrome ImpersonateTarget if curl_cffi is installed in runtime."""
    try:
        import curl_cffi  # noqa: F401
        from yt_dlp.networking.impersonate import ImpersonateTarget

        return ImpersonateTarget.from_str("chrome")
    except Exception:
        return None


class _YtDlpLogger:
    """Capture yt-dlp warnings/errors in server logs and track HTTP 429/403 rate limits."""

    def __init__(self) -> None:
        self.saw_rate_limit = False

    def debug(self, msg: str) -> None:
        return

    def warning(self, msg: str) -> None:
        lower = msg.lower()
        if "http error 429" in lower or "too many requests" in lower:
            self.saw_rate_limit = True
        _YTDLP_LOG.warning("yt-dlp: %s", msg)

    def error(self, msg: str) -> None:
        lower = msg.lower()
        if "http error 429" in lower or "too many requests" in lower:
            self.saw_rate_limit = True
        _YTDLP_LOG.error("yt-dlp: %s", msg)


_YOUTUBE_CLIENT_PROFILES: tuple[tuple[dict[str, Any] | None, bool], ...] = (
    ({"youtube": {"player_client": ["tv_downgraded"]}}, True),
    ({"youtube": {"player_client": ["web_safari", "web"]}}, True),
    ({"youtube": {"player_client": ["visionos", "android_vr"]}}, False),
)

_YOUTUBE_FAST_EXTRACT_PROFILES: tuple[tuple[dict[str, Any] | None, bool], ...] = (
    (
        {
            "youtube": {
                "player_client": ["tv_downgraded"],
                "player_skip": ["js", "webpage", "configs"],
            }
        },
        True,
    ),
    ({"youtube": {"player_client": ["web_safari", "web"]}}, True),
    ({"youtube": {"player_client": ["visionos", "android_vr"]}}, False),
)

_YOUTUBE_NO_COOKIES_PROFILES: tuple[tuple[dict[str, Any] | None, bool], ...] = (
    ({"youtube": {"player_client": ["visionos", "android_vr"]}}, False),
    (None, False),
)


def _select_client_profiles(
    platform_id: PlatformId, has_cookies: bool, *, fast_extract: bool = False
) -> tuple[tuple[dict[str, Any] | None, bool], ...]:
    if platform_id != "youtube":
        return ((None, True),)
    if not has_cookies:
        return _YOUTUBE_NO_COOKIES_PROFILES
    return _YOUTUBE_FAST_EXTRACT_PROFILES if fast_extract else _YOUTUBE_CLIENT_PROFILES

_download_semaphore: asyncio.Semaphore | None = None
_semaphore_limit: int | None = None
_extract_semaphore = asyncio.Semaphore(2)
_ACTIVE_TEMP_DIRS: set[Path] = set()
_ACTIVE_TEMP_DIRS_LOCK = threading.Lock()

_EXTRACT_CACHE_MAX_SIZE = 50
_EXTRACT_CACHE_TTL_SECONDS = 300.0
_EXTRACT_CACHE: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
_EXTRACT_CACHE_LOCK = threading.Lock()
_HEAVY_EXTRACT_KEYS = frozenset(
    {
        "automatic_captions",
        "subtitles",
        "heatmap",
        "chapters",
        "comments",
        "thumbnails",
        "requested_subtitles",
        "storyboards",
    }
)

ProgressCallback = Callable[[str, float, int | None, int | None], None]


class DownloadCancelledError(Exception):
    """Raised inside yt-dlp hooks when an async download job is cancelled."""


class MediaError(Exception):
    """Domain error with standardized error_code and user-friendly Russian message."""

    def __init__(self, error_code: str, detail: str, status_code: int = 400) -> None:
        super().__init__(detail)
        self.error_code = error_code
        self.detail = detail
        self.status_code = status_code


@dataclass
class DownloadedMedia:
    """Metadata and disk location for a downloaded media file."""

    file_path: Path
    temp_dir: Path
    filename: str
    content_type: str
    title: str
    platform: PlatformId
    ext: str
    filesize: int


@dataclass
class DirectStreamMedia:
    """Resolved progressive MP4 stream metadata for zero-temp direct proxying."""

    stream_url: str
    headers: dict[str, str]
    filename: str
    content_type: str
    title: str
    platform: PlatformId
    ext: str
    filesize: int | None


def _normalize_cache_key(url: str) -> str:
    """Normalize a URL into a canonical cache key (lowercase scheme/host, no fragment)."""
    stripped = url.strip()
    parts = urlsplit(stripped)
    if not parts.scheme or not parts.netloc:
        return stripped
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, parts.query, ""))


def _purge_expired_cache_locked(now: float) -> None:
    expired_keys = [
        key
        for key, (ts, _info) in _EXTRACT_CACHE.items()
        if (now - ts) > _EXTRACT_CACHE_TTL_SECONDS
    ]
    for key in expired_keys:
        _EXTRACT_CACHE.pop(key, None)


def _get_cached_extract_info(url: str) -> dict[str, Any] | None:
    """Return cached raw yt-dlp info dict if present and within TTL."""
    key = _normalize_cache_key(url)
    now = time.monotonic()
    with _EXTRACT_CACHE_LOCK:
        entry = _EXTRACT_CACHE.get(key)
        if entry is None:
            return None
        ts, info = entry
        if (now - ts) > _EXTRACT_CACHE_TTL_SECONDS:
            _EXTRACT_CACHE.pop(key, None)
            return None
        _EXTRACT_CACHE.move_to_end(key)
        return info


def _set_cached_extract_info(url: str, info: dict[str, Any]) -> None:
    """Store slimmed raw yt-dlp info dict in the bounded TTL cache."""
    key = _normalize_cache_key(url)
    slimmed = {k: v for k, v in info.items() if k not in _HEAVY_EXTRACT_KEYS}
    now = time.monotonic()
    with _EXTRACT_CACHE_LOCK:
        _purge_expired_cache_locked(now)
        _EXTRACT_CACHE[key] = (now, slimmed)
        _EXTRACT_CACHE.move_to_end(key)
        while len(_EXTRACT_CACHE) > _EXTRACT_CACHE_MAX_SIZE:
            _EXTRACT_CACHE.popitem(last=False)


def clear_extract_cache() -> None:
    """Clear all cached extract metadata (primarily for tests)."""
    with _EXTRACT_CACHE_LOCK:
        _EXTRACT_CACHE.clear()


def get_download_semaphore(limit: int) -> asyncio.Semaphore:
    """Return a shared semaphore configured for the given concurrency limit."""
    global _download_semaphore, _semaphore_limit
    if _download_semaphore is None or _semaphore_limit != limit:
        _download_semaphore = asyncio.Semaphore(limit)
        _semaphore_limit = limit
    return _download_semaphore


def detect_platform(url: str, extractor_key: str | None = None) -> tuple[PlatformId, str]:
    """Identify normalized platform ID and display name from URL or yt-dlp extractor."""
    hostname = (urlsplit(url).hostname or "").lower().removeprefix("www.")
    for domains, platform_id in _DOMAIN_PLATFORM_MAP:
        if any(hostname == d or hostname.endswith(f".{d}") for d in domains):
            return platform_id, _PLATFORM_NAMES[platform_id]

    if extractor_key:
        ext_lower = extractor_key.lower()
        for platform_id in _PLATFORM_NAMES:
            if platform_id != "other" and platform_id in ext_lower:
                return platform_id, _PLATFORM_NAMES[platform_id]
        if ext_lower not in {"generic", "html5"}:
            return "other", extractor_key

    return "other", _PLATFORM_NAMES["other"]


@contextmanager
def _cookies_file_context(
    cookies_b64: str | None, base_dir: Path | None = None
) -> Iterator[str | None]:
    """Decode YTDLP_COOKIES_B64 into a restricted temporary file if configured."""
    if not cookies_b64 or not cookies_b64.strip():
        yield None
        return

    try:
        decoded = base64.b64decode(cookies_b64.strip(), validate=True)
    except (binascii.Error, ValueError):
        yield None
        return

    if not decoded or not decoded.strip():
        yield None
        return

    tmp_dir_arg: str | None = None
    if base_dir is not None:
        try:
            base_dir.mkdir(parents=True, exist_ok=True)
            tmp_dir_arg = str(base_dir)
        except OSError:
            tmp_dir_arg = None

    fd, tmp_path = tempfile.mkstemp(
        prefix="clipvault_cookies_", suffix=".txt", dir=tmp_dir_arg
    )
    try:
        os.chmod(tmp_path, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(decoded)
        yield tmp_path
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _map_ytdlp_error(exc: Exception, *, is_download: bool = False) -> MediaError:
    """Translate yt-dlp exceptions into standardized ClipVault error codes."""
    msg = str(exc).lower()

    if "unsupported url" in msg:
        return MediaError(
            "UNSUPPORTED_URL",
            "Эта ссылка или платформа не поддерживается.",
            status_code=400,
        )

    bot_markers = (
        "not a bot",
        "confirm you’re not a bot",
        "confirm you're not a bot",
        "captcha",
        "http error 429",
        "error 429",
        "too many requests",
        "sign in to confirm",
        "use --cookies",
        "cookies-from-browser",
        "cookies are needed",
        "rate-limit",
        "rate limit",
    )
    if any(marker in msg for marker in bot_markers):
        return MediaError(
            "BOT_CHECK",
            "Платформа запросила проверку на бота или авторизацию. Попробуйте позже.",
            status_code=403,
        )

    private_markers = (
        "private video",
        "this video is private",
        "is private",
        "members-only",
        "subscribers-only",
        "requires payment",
        "login required",
        "sign in if you've been granted access",
        "age-restricted",
    )
    if any(marker in msg for marker in private_markers):
        return MediaError(
            "PRIVATE_VIDEO",
            "Это видео приватное или доступ к нему ограничен.",
            status_code=403,
        )

    geo_markers = (
        "this video is not available",
        "video unavailable",
        "not available in your country",
        "geo-restricted",
        "blocked it in your country",
        "has not made this video available",
        "copyright grounds",
    )
    if any(marker in msg for marker in geo_markers):
        return MediaError(
            "GEO_BLOCKED",
            "Видео недоступно в регионе сервера (гео-ограничение или удалено платформой).",
            status_code=403,
        )

    if "file is larger than max-filesize" in msg or "max-filesize" in msg:
        return MediaError(
            "DOWNLOAD_FAILED",
            "Размер видео превышает допустимый лимит сервера.",
            status_code=400,
        )

    if is_download:
        return MediaError(
            "DOWNLOAD_FAILED",
            "Не удалось скачать видео. Попробуйте другое качество или повторите позже.",
            status_code=502,
        )

    return MediaError(
        "EXTRACTION_FAILED",
        "Не удалось получить информацию о видео по этой ссылке.",
        status_code=502,
    )


def _normalize_info_dict(info: dict[str, Any]) -> dict[str, Any]:
    """Unwrap single-entry playlist wrappers returned by some extractors."""
    if info.get("_type") == "playlist" or "entries" in info:
        entries = [entry for entry in (info.get("entries") or []) if entry]
        if not entries:
            raise MediaError(
                "EXTRACTION_FAILED",
                "Не удалось найти видео по указанной ссылке.",
                status_code=404,
            )
        return entries[0]
    return info


def _check_duration(info: dict[str, Any], settings: Settings) -> int | None:
    """Reject live/upcoming streams and ensure media does not exceed MAX_DURATION_SECONDS."""
    if info.get("is_live") or info.get("live_status") in {"is_live", "is_upcoming"}:
        raise MediaError(
            "UNSUPPORTED_URL",
            "Прямые трансляции и предстоящие эфиры не поддерживаются.",
            status_code=400,
        )

    raw_duration = info.get("duration")
    if raw_duration is None:
        return None
    try:
        duration_sec = int(round(float(raw_duration)))
    except (TypeError, ValueError):
        return None

    if duration_sec > settings.max_duration_seconds:
        max_minutes = max(1, settings.max_duration_seconds // 60)
        raise MediaError(
            "TOO_LONG",
            f"Видео слишком длинное ({duration_sec // 60} мин). Максимум — {max_minutes} мин.",
            status_code=400,
        )
    return max(0, duration_sec)


def _sanitize_thumbnail_url(raw_thumb: Any) -> str | None:
    """Allow only valid absolute http/https thumbnail URLs."""
    if not isinstance(raw_thumb, str):
        return None
    trimmed = raw_thumb.strip()
    if not trimmed:
        return None
    parts = urlsplit(trimmed)
    if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
        return None
    return trimmed


def _effective_resolution(fmt: dict[str, Any]) -> int:
    """Return short-side resolution so portrait 1080x1920 videos count as 1080p."""
    height = fmt.get("height") or 0
    width = fmt.get("width") or 0
    if height > 0 and width > 0:
        return min(int(height), int(width))
    return int(max(height, width, 0))


def _estimate_format_size(fmt: dict[str, Any], duration: int | None) -> int | None:
    size = fmt.get("filesize") or fmt.get("filesize_approx")
    if size:
        return int(size)
    tbr = fmt.get("tbr") or fmt.get("vbr") or fmt.get("abr")
    if tbr and duration:
        return int((float(tbr) * 1000 / 8) * duration)
    return None


def build_curated_formats(info: dict[str, Any], duration: int | None) -> list[VideoFormat]:
    """Build curated iOS-friendly MP4/MP3 options filtered by available resolutions."""
    raw_formats: list[dict[str, Any]] = info.get("formats") or []
    ffmpeg_ok = is_ffmpeg_available()

    video_formats = [
        f
        for f in raw_formats
        if f.get("vcodec") != "none" and (f.get("height") or f.get("width") or f.get("vcodec"))
    ]
    audio_formats = [
        f for f in raw_formats if f.get("acodec") not in (None, "none") and f.get("vcodec") == "none"
    ]

    best_audio_size: int | None = None
    if audio_formats:
        best_audio = max(audio_formats, key=lambda f: float(f.get("abr") or f.get("tbr") or 0))
        best_audio_size = _estimate_format_size(best_audio, duration)

    resolutions = [_effective_resolution(f) for f in video_formats]
    known_resolutions = [r for r in resolutions if r > 0]
    max_res = max(known_resolutions) if known_resolutions else 0

    def _approx_size_for_cap(max_cap: int | None) -> int | None:
        candidates = [
            f
            for f in video_formats
            if max_cap is None or (_effective_resolution(f) <= max_cap and _effective_resolution(f) > 0)
        ]
        if not candidates:
            return None
        chosen = max(
            candidates,
            key=lambda f: (_effective_resolution(f), float(f.get("tbr") or 0)),
        )
        v_size = _estimate_format_size(chosen, duration)
        if v_size is None:
            return None
        if chosen.get("acodec") == "none" and best_audio_size:
            return v_size + best_audio_size
        return v_size

    curated: list[VideoFormat] = []
    tier_specs = (
        ("best_1080", "1080p HD (MP4)", "1080p", 1080),
        ("best_720", "720p HD (MP4)", "720p", 720),
        ("best_480", "480p SD (MP4)", "480p", 480),
    )

    if known_resolutions:
        for fmt_id, label, quality, threshold in tier_specs:
            if max_res >= threshold:
                curated.append(
                    VideoFormat(
                        id=fmt_id,
                        label=label,
                        quality=quality,
                        ext="mp4",
                        is_audio_only=False,
                        filesize_approx=_approx_size_for_cap(threshold),
                    )
                )
    elif info.get("_fast_metadata_only"):
        # Fast YouTube metadata preview skipped JS format decryption; expose standard tiers
        # with bitrate-based estimates. Actual download selects best available <= cap.
        bitrate_kbps_map = {1080: 3200, 720: 1600, 480: 800}
        for fmt_id, label, quality, threshold in tier_specs:
            est_size = (
                int((bitrate_kbps_map[threshold] * 1000 / 8) * duration)
                if duration
                else None
            )
            curated.append(
                VideoFormat(
                    id=fmt_id,
                    label=label,
                    quality=quality,
                    ext="mp4",
                    is_audio_only=False,
                    filesize_approx=est_size,
                )
            )

    has_video = bool(video_formats) or not audio_formats
    if has_video:
        curated.append(
            VideoFormat(
                id="best",
                label="Лучшее качество (MP4)",
                quality="best",
                ext="mp4",
                is_audio_only=False,
                filesize_approx=_approx_size_for_cap(None),
            )
        )

    audio_ext = "mp3" if ffmpeg_ok else "m4a"
    audio_label = "Только аудио (MP3)" if ffmpeg_ok else "Только аудио (M4A)"
    mp3_size = best_audio_size
    if mp3_size is None and duration:
        mp3_size = int((192 * 1000 / 8) * duration)

    curated.append(
        VideoFormat(
            id="audio_mp3",
            label=audio_label,
            quality="audio",
            ext=audio_ext,
            is_audio_only=True,
            filesize_approx=mp3_size,
        )
    )

    return curated


def _ytdlp_error_priority(err: MediaError) -> int:
    """Rank mapped yt-dlp errors so specific failure reasons outrank generic ones."""
    if err.error_code == "GEO_BLOCKED":
        return 3
    if err.error_code == "BOT_CHECK":
        return 2
    if err.error_code == "DOWNLOAD_FAILED" and err.status_code == 400:
        return 2
    return 1


def _update_best_ytdlp_error(
    exc: Exception,
    *,
    is_download: bool,
    current_best: tuple[MediaError, Exception] | None,
) -> tuple[MediaError, Exception]:
    """Map a yt-dlp exception, raising immediately on definitive errors or keeping the best fallback error."""
    mapped = _map_ytdlp_error(exc, is_download=is_download)
    # Do not retry other client profiles for definitively unsupported/private links
    if mapped.error_code in {"UNSUPPORTED_URL", "PRIVATE_VIDEO"}:
        raise mapped from exc
    if current_best is None or _ytdlp_error_priority(mapped) >= _ytdlp_error_priority(current_best[0]):
        return (mapped, exc)
    return current_best


_TIKWM_API_URL = "https://www.tikwm.com/api/"


def _safe_tikwm_media_url(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    candidate = raw.strip()
    if not candidate:
        return None
    if candidate.startswith("/"):
        candidate = urljoin("https://www.tikwm.com", candidate)
    try:
        return validate_strict_url_sync(candidate)
    except UrlValidationError:
        return None


def _extract_tiktok_via_tikwm(url: str) -> dict[str, Any] | None:
    """Fallback TikTok metadata/stream extractor when regional EC2 IPs are geo-blocked."""
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            resp = client.post(
                _TIKWM_API_URL,
                data={"url": url, "hd": "1"},
                headers={"User-Agent": "Mozilla/5.0 (compatible; ClipVault/1.0)"},
            )
            if resp.status_code != 200:
                return None
            payload = resp.json()
    except Exception as exc:
        _YTDLP_LOG.warning("tikwm fallback failed: %s", exc)
        return None

    if not isinstance(payload, dict) or payload.get("code") != 0:
        return None
    data = payload.get("data")
    if not isinstance(data, dict):
        return None

    hd_url = _safe_tikwm_media_url(data.get("hdplay"))
    sd_url = _safe_tikwm_media_url(data.get("play"))
    music_url = _safe_tikwm_media_url(data.get("music"))
    if not (hd_url or sd_url or music_url):
        return None

    formats: list[dict[str, Any]] = []
    if hd_url:
        formats.append(
            {
                "format_id": "tikwm_hd",
                "url": hd_url,
                "ext": "mp4",
                "protocol": "https",
                "vcodec": "h264",
                "acodec": "aac",
                "width": 1080,
                "height": 1920,
                "filesize": data.get("hd_size") or None,
            }
        )
    if sd_url and sd_url != hd_url:
        formats.append(
            {
                "format_id": "tikwm_sd",
                "url": sd_url,
                "ext": "mp4",
                "protocol": "https",
                "vcodec": "h264",
                "acodec": "aac",
                "width": 720,
                "height": 1280,
                "filesize": data.get("size") or None,
            }
        )
    if music_url:
        formats.append(
            {
                "format_id": "tikwm_audio",
                "url": music_url,
                "ext": "mp3",
                "protocol": "https",
                "vcodec": "none",
                "acodec": "mp3",
            }
        )

    author = data.get("author") if isinstance(data.get("author"), dict) else {}
    uploader = author.get("nickname") or author.get("unique_id")
    raw_thumb = data.get("origin_cover") or data.get("cover")
    thumb_url = _sanitize_thumbnail_url(
        urljoin("https://www.tikwm.com", raw_thumb)
        if isinstance(raw_thumb, str) and raw_thumb.startswith("/")
        else raw_thumb
    )

    return {
        "id": str(data.get("id") or uuid.uuid4().hex[:12]),
        "title": str(data.get("title") or "TikTok Video").strip() or "TikTok Video",
        "uploader": str(uploader).strip() if uploader else None,
        "duration": data.get("duration"),
        "thumbnail": thumb_url,
        "webpage_url": url,
        "extractor_key": "TikTok",
        "_source": "tikwm",
        "formats": formats,
    }


def _download_tiktok_via_tikwm(
    url: str,
    format_id: str,
    temp_dir: Path,
    settings: Settings,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> dict[str, Any] | None:
    """Download TikTok MP4/MP3 stream resolved via tikwm into temp_dir with SSRF & size checks."""
    cached = _get_cached_extract_info(url)
    info = cached if (cached and cached.get("_source") == "tikwm") else _extract_tiktok_via_tikwm(url)
    if not info:
        return None

    _check_duration(info, settings)
    formats = info.get("formats") or []
    target_fmt: dict[str, Any] | None = None
    if format_id == "audio_mp3":
        target_fmt = next((f for f in formats if f.get("format_id") == "tikwm_audio"), None)
        if target_fmt is None:
            target_fmt = next((f for f in formats if f.get("url")), None)
    elif format_id in {"best_480", "best_720"}:
        target_fmt = next((f for f in formats if f.get("format_id") == "tikwm_sd"), None) or next(
            (f for f in formats if f.get("format_id") == "tikwm_hd"), None
        )
    else:
        target_fmt = next((f for f in formats if f.get("format_id") == "tikwm_hd"), None) or next(
            (f for f in formats if f.get("format_id") == "tikwm_sd"), None
        )

    if not target_fmt or not isinstance(target_fmt.get("url"), str):
        return None

    stream_url = validate_strict_url_sync(target_fmt["url"])
    ext = "mp3" if target_fmt.get("ext") == "mp3" else "mp4"
    out_path = temp_dir / f"{info.get('id', 'tiktok')}.{ext}"

    with httpx.Client(timeout=30.0, follow_redirects=False) as client:
        current_url = stream_url
        for hop in range(6):
            if cancel_event is not None and cancel_event.is_set():
                raise DownloadCancelledError("Download cancelled.")
            with client.stream(
                "GET",
                current_url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; ClipVault/1.0)"},
            ) as resp:
                if resp.status_code in {301, 302, 303, 307, 308}:
                    loc = resp.headers.get("location")
                    if not loc or hop >= 5:
                        return None
                    current_url = validate_strict_url_sync(urljoin(current_url, loc))
                    continue
                if resp.status_code != 200:
                    return None

                total_bytes = int(resp.headers.get("content-length") or 0)
                if total_bytes > settings.max_filesize_bytes:
                    raise MediaError(
                        "DOWNLOAD_FAILED",
                        f"Размер файла превышает допустимый лимит ({settings.max_filesize_mb} МБ).",
                        status_code=400,
                    )

                received = 0
                with out_path.open("wb") as fh:
                    for chunk in resp.iter_bytes(chunk_size=65536):
                        if cancel_event is not None and cancel_event.is_set():
                            raise DownloadCancelledError("Download cancelled.")
                        received += len(chunk)
                        if received > settings.max_filesize_bytes:
                            raise MediaError(
                                "DOWNLOAD_FAILED",
                                f"Размер файла превышает допустимый лимит ({settings.max_filesize_mb} МБ).",
                                status_code=400,
                            )
                        fh.write(chunk)
                        if progress_callback is not None and total_bytes > 0:
                            pct = round(min(99.0, (received / total_bytes) * 100.0), 1)
                            progress_callback("downloading", pct, None, None)
                return info
    return None


def _run_ytdlp_extract(url: str, settings: Settings) -> dict[str, Any]:
    """Synchronously extract video info with YouTube client profile fallbacks."""
    platform_id, platform_name = detect_platform(url)

    best_error: tuple[MediaError, Exception] | None = None
    impersonate_target = _get_chrome_impersonate_target()
    with _cookies_file_context(settings.ytdlp_cookies_b64, settings.tmp_base_dir) as cookie_file:
        profiles = _select_client_profiles(
            platform_id, bool(cookie_file), fast_extract=True
        )
        for profile, use_cookies in profiles:
            ytdlp_logger = _YtDlpLogger()
            is_fast_js_skip = bool(
                profile
                and isinstance(profile.get("youtube"), dict)
                and "js" in (profile["youtube"].get("player_skip") or ())
            )
            ydl_opts: dict[str, Any] = {
                "quiet": True,
                "no_warnings": False,
                "logger": ytdlp_logger,
                "noplaylist": True,
                "playlist_items": "1",
                "skip_download": True,
                "socket_timeout": 20,
                "source_address": "0.0.0.0",
            }
            if is_fast_js_skip:
                ydl_opts["js_runtimes"] = {}
                ydl_opts["ignore_no_formats_error"] = True
            if impersonate_target is not None:
                ydl_opts["impersonate"] = impersonate_target
            if settings.ytdlp_proxy and platform_id == "youtube":
                ydl_opts["proxy"] = settings.ytdlp_proxy
            if cookie_file and use_cookies:
                ydl_opts["cookiefile"] = cookie_file
            if profile is not None:
                ydl_opts["extractor_args"] = profile

            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                if not info:
                    raise MediaError(
                        "EXTRACTION_FAILED",
                        "Не удалось извлечь данные о видео.",
                        status_code=502,
                    )
                normalized = _normalize_info_dict(info)
                if is_fast_js_skip:
                    availability = str(normalized.get("availability") or "").lower()
                    if availability in {"private", "needs_auth", "subscriber_only", "premium_only"}:
                        raise MediaError(
                            "PRIVATE_VIDEO",
                            "Это приватное видео или оно требует доступа к аккаунту.",
                            status_code=403,
                        )
                    _check_duration(normalized, settings)
                    has_usable_meta = bool(str(normalized.get("title") or "").strip()) and (
                        normalized.get("duration") is not None or bool(normalized.get("formats"))
                    )
                    if not has_usable_meta:
                        continue
                    normalized["_fast_metadata_only"] = True
                return normalized
            except MediaError:
                raise
            except Exception as exc:
                if ytdlp_logger.saw_rate_limit:
                    raise MediaError(
                        "BOT_CHECK",
                        f"{platform_name} временно ограничил запросы с IP сервера (429). Попробуйте через минуту.",
                        status_code=429,
                    ) from exc
                best_error = _update_best_ytdlp_error(exc, is_download=False, current_best=best_error)

    if platform_id == "tiktok":
        tikwm_info = _extract_tiktok_via_tikwm(url)
        if tikwm_info is not None:
            return tikwm_info

    assert best_error is not None
    raise best_error[0] from best_error[1]


async def _extract_info_guarded(url: str, cfg: Settings) -> tuple[dict[str, Any], bool]:
    """Fetch extract info from cache or yt-dlp under _extract_semaphore."""
    cached_info = _get_cached_extract_info(url)
    if cached_info is not None:
        return cached_info, True

    async with _extract_semaphore:
        cached_info = _get_cached_extract_info(url)
        if cached_info is not None:
            return cached_info, True
        info = await asyncio.to_thread(_run_ytdlp_extract, url, cfg)
        return info, False


async def extract_info(url: str, settings: Settings | None = None) -> ExtractResponse:
    """Extract normalized video metadata and curated formats for the given URL."""
    cfg = settings or get_settings()
    info, from_cache = await _extract_info_guarded(url, cfg)

    duration = _check_duration(info, cfg)
    platform_id, platform_name = detect_platform(url, info.get("extractor_key") or info.get("extractor"))

    video_id = str(info.get("id") or uuid.uuid4().hex[:12])
    title = str(info.get("title") or "ClipVault Video").strip()
    uploader = info.get("uploader") or info.get("channel") or info.get("creator")
    thumbnail_url = _sanitize_thumbnail_url(info.get("thumbnail"))
    canonical_url = str(info.get("webpage_url") or url)
    formats = build_curated_formats(info, duration)

    if not from_cache:
        _set_cached_extract_info(url, info)
        if canonical_url != url:
            _set_cached_extract_info(canonical_url, info)

    return ExtractResponse(
        id=video_id,
        url=canonical_url,
        title=title,
        uploader=str(uploader) if uploader else None,
        platform=platform_id,
        platform_name=platform_name,
        duration=duration,
        thumbnail_url=thumbnail_url,
        formats=formats,
    )


def _sanitize_filename(title: str, ext: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", title).strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        cleaned = "clipvault_media"
    return f"{cleaned[:100]}.{ext}"


_SAFE_PROXY_HEADER_NAMES: dict[str, str] = {
    "user-agent": "User-Agent",
    "referer": "Referer",
    "cookie": "Cookie",
    "accept": "Accept",
    "accept-language": "Accept-Language",
    "origin": "Origin",
}

_DISALLOWED_IOS_VCODECS = ("vp9", "vp09", "vp8", "av01", "bytevc")
_DISALLOWED_IOS_ACODECS = ("opus", "vorbis", "flac")


def _extract_safe_proxy_headers(info: dict[str, Any], fmt: dict[str, Any]) -> dict[str, str]:
    merged: dict[str, Any] = {}
    if isinstance(info.get("http_headers"), dict):
        merged.update(info["http_headers"])
    if isinstance(fmt.get("http_headers"), dict):
        merged.update(fmt["http_headers"])

    headers: dict[str, str] = {}
    for raw_key, raw_val in merged.items():
        canonical = _SAFE_PROXY_HEADER_NAMES.get(str(raw_key).strip().lower())
        if canonical and isinstance(raw_val, str) and raw_val.strip():
            headers[canonical] = raw_val.strip()

    if "Cookie" not in headers:
        cookies_val = fmt.get("cookies") or info.get("cookies")
        if isinstance(cookies_val, str) and cookies_val.strip():
            headers["Cookie"] = cookies_val.strip()
    return headers


def _select_direct_mp4_format(
    info: dict[str, Any], format_id: str, settings: Settings
) -> dict[str, Any] | None:
    if info.get("_fast_metadata_only"):
        return None
    raw_formats: list[dict[str, Any]] = info.get("formats") or []
    if not raw_formats and info.get("url"):
        raw_formats = [info]
    if not raw_formats:
        return None

    has_separate_audio = any(
        f.get("vcodec") == "none" and f.get("acodec") not in (None, "none")
        for f in raw_formats
    )
    has_dash_video_only = any(
        f.get("vcodec") != "none" and f.get("acodec") == "none"
        for f in raw_formats
    )
    all_video_res = [
        _effective_resolution(f)
        for f in raw_formats
        if f.get("vcodec") != "none" and (f.get("height") or f.get("width"))
    ]
    max_available_res = max(all_video_res) if all_video_res else 0

    tier_bounds: dict[str, tuple[int, int]] = {
        "best_1080": (900, 1080),
        "best_720": (600, 720),
        "best_480": (400, 480),
    }

    candidates: list[dict[str, Any]] = []
    for fmt in raw_formats:
        stream_url = fmt.get("url")
        if not isinstance(stream_url, str) or not stream_url.strip():
            continue

        if (fmt.get("ext") or "").lower() != "mp4":
            continue

        protocol = fmt.get("protocol")
        if protocol is not None:
            if str(protocol).lower() not in {"http", "https"}:
                continue
        else:
            path_lower = urlsplit(stream_url).path.lower()
            if path_lower.endswith((".m3u8", ".mpd")):
                continue

        raw_vcodec = fmt.get("vcodec")
        vcodec = str(raw_vcodec).lower() if raw_vcodec is not None else ""
        if vcodec == "none":
            continue
        if not vcodec and not (fmt.get("height") or fmt.get("width")):
            if has_separate_audio or len(raw_formats) > 1:
                continue
        if vcodec and (
            any(bad in vcodec for bad in _DISALLOWED_IOS_VCODECS)
            or vcodec == "av1"
            or vcodec.startswith("av1.")
        ):
            continue

        raw_acodec = fmt.get("acodec")
        acodec = str(raw_acodec).lower() if raw_acodec is not None else None
        if acodec == "none":
            continue
        if acodec is None:
            if has_separate_audio:
                continue
            if vcodec and not ("avc1" in vcodec or "h264" in vcodec):
                continue
        elif any(bad in acodec for bad in _DISALLOWED_IOS_ACODECS):
            continue

        eff_res = _effective_resolution(fmt)
        if format_id in tier_bounds:
            min_res, max_res = tier_bounds[format_id]
            if not (min_res <= eff_res <= max_res):
                continue

        raw_size = fmt.get("filesize") or fmt.get("filesize_approx")
        if raw_size:
            try:
                if int(raw_size) > settings.max_filesize_bytes:
                    continue
            except (TypeError, ValueError):
                pass

        candidates.append(fmt)

    if not candidates:
        return None

    def _rank(fmt: dict[str, Any]) -> tuple[int, int, float]:
        vc = str(fmt.get("vcodec") or "").lower()
        is_h264 = 1 if ("avc1" in vc or "h264" in vc) else 0
        return (_effective_resolution(fmt), is_h264, float(fmt.get("tbr") or fmt.get("vbr") or 0))

    chosen = max(candidates, key=_rank)

    if format_id == "best":
        prog_res = _effective_resolution(chosen)
        allow_best = prog_res >= max_available_res and (prog_res > 0 or not has_dash_video_only)
        if not allow_best:
            return None

    return chosen


async def resolve_direct_mp4_stream(
    url: str,
    format_id: str = "best",
    settings: Settings | None = None,
    *,
    extract_if_missing: bool = True,
) -> DirectStreamMedia | None:
    """Resolve a direct progressive H.264 MP4 stream URL for zero-temp proxying."""
    if format_id == "audio_mp3" or format_id not in ALLOWED_FORMAT_IDS:
        return None

    cfg = settings or get_settings()
    platform_hint, _ = detect_platform(url)
    info = _get_cached_extract_info(url)
    if info is None:
        if not extract_if_missing:
            return None
        # YouTube with cookies uses fast metadata / DASH server jobs; avoid wasted extract before job spawn
        if platform_hint == "youtube" and cfg.ytdlp_cookies_b64:
            return None
        info, from_cache = await _extract_info_guarded(url, cfg)
        _check_duration(info, cfg)
        if not from_cache:
            _set_cached_extract_info(url, info)
    else:
        _check_duration(info, cfg)

    chosen = _select_direct_mp4_format(info, format_id, cfg)
    if chosen is None:
        return None

    raw_stream_url = str(chosen["url"]).strip()
    try:
        safe_stream_url = await validate_strict_url(raw_stream_url)
    except UrlValidationError:
        return None

    raw_size = chosen.get("filesize") or chosen.get("filesize_approx")
    filesize: int | None = None
    if raw_size:
        try:
            filesize = int(raw_size)
        except (TypeError, ValueError):
            filesize = None
    if filesize is not None and filesize > cfg.max_filesize_bytes:
        return None

    title = str(info.get("title") or "ClipVault Video").strip()
    platform_id, _ = detect_platform(url, info.get("extractor_key") or info.get("extractor"))
    ext = "mp4"

    return DirectStreamMedia(
        stream_url=safe_stream_url,
        headers=_extract_safe_proxy_headers(info, chosen),
        filename=_sanitize_filename(title, ext),
        content_type="video/mp4",
        title=title,
        platform=platform_id,
        ext=ext,
        filesize=filesize,
    )


def _probe_codecs(file_path: Path) -> tuple[str | None, str | None]:
    """Return (video_codec, audio_codec) using ffprobe, or (None, None) on failure."""
    if not is_ffprobe_available():
        return None, None
    try:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name",
                "-of",
                "json",
                str(file_path),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )
        data = json.loads(proc.stdout or "{}")
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError):
        return None, None

    vcodec: str | None = None
    acodec: str | None = None
    for stream in data.get("streams") or []:
        stype = stream.get("codec_type")
        sname = (stream.get("codec_name") or "").lower()
        if stype == "video" and vcodec is None:
            vcodec = sname
        elif stype == "audio" and acodec is None:
            acodec = sname
    return vcodec, acodec


def _mp4_has_faststart(file_path: Path) -> bool:
    """Return True if top-level MP4 `moov` box appears before `mdat` within 32 boxes."""
    try:
        with open(file_path, "rb") as handle:
            for _ in range(32):
                header = handle.read(8)
                if len(header) < 8:
                    return False
                size, box_type = struct.unpack(">I4s", header)
                if box_type == b"moov":
                    return True
                if box_type == b"mdat":
                    return False
                if size == 0:
                    return False
                if size == 1:
                    ext_header = handle.read(8)
                    if len(ext_header) < 8:
                        return False
                    (largesize,) = struct.unpack(">Q", ext_header)
                    if largesize < 16:
                        return False
                    handle.seek(largesize - 16, os.SEEK_CUR)
                elif size >= 8:
                    handle.seek(size - 8, os.SEEK_CUR)
                else:
                    return False
    except (OSError, struct.error, ValueError):
        return False
    return False


def _terminate_process(proc: subprocess.Popen[Any]) -> None:
    """Terminate a subprocess gracefully, escalating to SIGKILL after 2s."""
    try:
        proc.terminate()
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    except OSError:
        pass


def _ensure_ios_compatible_mp4(
    file_path: Path,
    temp_dir: Path,
    cancel_event: threading.Event | None = None,
) -> Path:
    """Guarantee iOS-native H.264/HEVC + AAC MP4 with +faststart within low RAM limits."""
    if not is_ffmpeg_available():
        return file_path

    gc.collect()
    vcodec, acodec = _probe_codecs(file_path)
    is_mp4 = file_path.suffix.lower() == ".mp4"
    is_h264 = vcodec == "h264"
    is_hevc = vcodec in {"hevc", "h265"}
    video_ok = is_h264 or is_hevc
    audio_ok = acodec in (None, "aac")
    is_ios_compatible = is_mp4 and video_ok and audio_ok

    # H.264 + AAC MP4 with faststart needs zero ffmpeg processing
    if is_mp4 and is_h264 and audio_ok and _mp4_has_faststart(file_path):
        return file_path

    target_path = temp_dir / f"{file_path.stem}_ios.mp4"

    if is_mp4 and is_h264 and audio_ok:
        cmd = [
            "ffmpeg",
            "-y",
            "-threads",
            "1",
            "-i",
            str(file_path),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(target_path),
        ]
    elif video_ok:
        # Copy H.264 or HEVC video without re-encoding (low RAM, ~15MB); tag HEVC as hvc1 for iOS QuickTime/AVPlayer
        video_args = ["-c:v", "copy", "-tag:v", "hvc1"] if is_hevc else ["-c:v", "copy"]
        audio_args = ["-c:a", "copy"] if audio_ok else ["-c:a", "aac", "-b:a", "128k"]
        cmd = [
            "ffmpeg",
            "-y",
            "-threads",
            "1",
            "-i",
            str(file_path),
            *video_args,
            *audio_args,
            "-movflags",
            "+faststart",
            str(target_path),
        ]
    else:
        # Low-RAM single-threaded H.264 fallback for VP9/AV1 so 512MB Render containers never OOM
        audio_args = ["-c:a", "copy"] if audio_ok else ["-c:a", "aac", "-b:a", "128k"]
        cmd = [
            "ffmpeg",
            "-y",
            "-threads",
            "1",
            "-i",
            str(file_path),
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "24",
            "-x264-params",
            "rc-lookahead=10:sync-lookahead=0:bframes=0",
            "-pix_fmt",
            "yuv420p",
            *audio_args,
            "-movflags",
            "+faststart",
            str(target_path),
        ]

    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        target_path.unlink(missing_ok=True)
        if not is_ios_compatible:
            raise MediaError(
                "DOWNLOAD_FAILED",
                "Не удалось конвертировать видео в совместимый формат MP4.",
                status_code=502,
            ) from exc
        return file_path

    deadline = time.monotonic() + 300.0
    while proc.poll() is None:
        if cancel_event is not None and cancel_event.is_set():
            _terminate_process(proc)
            target_path.unlink(missing_ok=True)
            raise DownloadCancelledError("Download cancelled.")
        if time.monotonic() >= deadline:
            _terminate_process(proc)
            target_path.unlink(missing_ok=True)
            if not is_ios_compatible:
                raise MediaError(
                    "DOWNLOAD_FAILED",
                    "Не удалось конвертировать видео в совместимый формат MP4.",
                    status_code=502,
                )
            return file_path
        time.sleep(0.2)

    if cancel_event is not None and cancel_event.is_set():
        target_path.unlink(missing_ok=True)
        raise DownloadCancelledError("Download cancelled.")

    if proc.returncode != 0 or not target_path.exists() or target_path.stat().st_size == 0:
        target_path.unlink(missing_ok=True)
        if not is_ios_compatible:
            raise MediaError(
                "DOWNLOAD_FAILED",
                "Не удалось конвертировать видео в совместимый формат MP4.",
                status_code=502,
            )
        return file_path

    if file_path.exists() and file_path != target_path:
        file_path.unlink(missing_ok=True)
    return target_path


def _find_downloaded_file(temp_dir: Path) -> Path:
    candidates = [
        p
        for p in temp_dir.iterdir()
        if p.is_file() and not p.name.endswith((".part", ".ytdl", ".tmp"))
    ]
    if not candidates:
        raise MediaError(
            "DOWNLOAD_FAILED",
            "Скачанный файл не найден на сервере.",
            status_code=502,
        )
    return max(candidates, key=lambda p: p.stat().st_size)


def _parse_progress_percent(data: dict[str, Any]) -> float:
    total = data.get("total_bytes") or data.get("total_bytes_estimate")
    downloaded = data.get("downloaded_bytes") or 0
    if total and total > 0:
        pct = (float(downloaded) / float(total)) * 100.0
        return round(max(0.0, min(99.0, pct)), 1)

    raw_pct = str(data.get("_percent_str") or "")
    cleaned = re.sub(r"\x1b\[[0-9;]*m", "", raw_pct).replace("%", "").strip()
    try:
        return round(max(0.0, min(99.0, float(cleaned))), 1)
    except ValueError:
        return 0.0


def _build_download_opts(
    temp_dir: Path,
    format_id: str,
    settings: Settings,
    cookie_file: str | None,
    profile: dict[str, Any] | None,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
    *,
    use_proxy: bool = False,
    ytdlp_logger: _YtDlpLogger | None = None,
) -> dict[str, Any]:
    ffmpeg_ok = is_ffmpeg_available()

    def _duration_match_filter(info_dict: dict[str, Any], *, incomplete: bool = False) -> str | None:
        _check_duration(info_dict, settings)
        return None

    opts: dict[str, Any] = {
        "outtmpl": str(temp_dir / "%(id)s.%(ext)s"),
        "quiet": True,
        "no_warnings": False,
        "logger": ytdlp_logger or _YtDlpLogger(),
        "noplaylist": True,
        "playlist_items": "1",
        "restrictfilenames": True,
        "max_filesize": settings.max_filesize_bytes,
        "match_filter": _duration_match_filter,
        "socket_timeout": 30,
        "source_address": "0.0.0.0",
        "retries": 2,
        "concurrent_fragment_downloads": 1,
    }
    impersonate_target = _get_chrome_impersonate_target()
    if impersonate_target is not None:
        opts["impersonate"] = impersonate_target
    if settings.ytdlp_proxy and use_proxy:
        opts["proxy"] = settings.ytdlp_proxy
    if cookie_file:
        opts["cookiefile"] = cookie_file
    if profile is not None:
        opts["extractor_args"] = profile

    if progress_callback is not None or cancel_event is not None:
        def _progress_hook(data: dict[str, Any]) -> None:
            if cancel_event is not None and cancel_event.is_set():
                raise DownloadCancelledError("Download cancelled.")
            if progress_callback is None:
                return
            status = data.get("status")
            if status == "downloading":
                pct = _parse_progress_percent(data)
                raw_speed = data.get("speed")
                speed_bps = int(raw_speed) if raw_speed is not None else None
                raw_eta = data.get("eta")
                eta_seconds = max(0, int(round(raw_eta))) if raw_eta is not None else None
                progress_callback("downloading", pct, speed_bps, eta_seconds)
            elif status == "finished":
                progress_callback("merging", 99.0, None, 0)

        def _postprocessor_hook(data: dict[str, Any]) -> None:
            if cancel_event is not None and cancel_event.is_set():
                raise DownloadCancelledError("Download cancelled.")
            if progress_callback is None:
                return
            if data.get("status") in ("started", "processing"):
                progress_callback("merging", 99.0, None, None)

        opts["progress_hooks"] = [_progress_hook]
        opts["postprocessor_hooks"] = [_postprocessor_hook]

    if format_id == "audio_mp3":
        if ffmpeg_ok:
            opts["format"] = "bestaudio/best"
            opts["postprocessors"] = [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ]
        else:
            opts["format"] = "ba[ext=m4a]/ba/b"
    else:
        height_caps = {"best_1080": 1080, "best_720": 720, "best_480": 480}
        h = height_caps.get(format_id, 1080)
        if ffmpeg_ok:
            opts["format"] = (
                f"bv*[vcodec^=avc1][height<={h}]+ba[acodec^=mp4a]/"
                f"bv*[vcodec^=avc1][width<={h}]+ba[acodec^=mp4a]/"
                f"bv*[vcodec~='^(hvc1|hev1|hevc)'][height<={h}]+ba[acodec^=mp4a]/"
                f"bv*[vcodec~='^(hvc1|hev1|hevc)'][width<={h}]+ba[acodec^=mp4a]/"
                f"b[ext=mp4][vcodec^=avc1][height<={h}]/"
                f"b[ext=mp4][vcodec^=avc1][width<={h}]/"
                f"b[ext=mp4][height<={h}]/"
                f"b[ext=mp4][width<={h}]/"
                f"bv*[height<={h}]+ba/bv*[width<={h}]+ba/b[height<={h}]/b[width<={h}]/b"
            )
            opts["merge_output_format"] = "mp4"
            opts["postprocessor_args"] = {"ffmpeg": ["-threads", "1", "-movflags", "+faststart"]}
        else:
            # Progressive single-stream fallback when ffmpeg is unavailable locally
            opts["format"] = (
                f"b[ext=mp4][vcodec^=avc1][height<={h}]/"
                f"b[ext=mp4][vcodec^=avc1][width<={h}]/"
                f"b[ext=mp4][height<={h}]/"
                f"b[ext=mp4][width<={h}]/"
                f"b[height<={h}]/b[width<={h}]/b"
            )

    return opts


def _clear_directory_contents(directory: Path) -> None:
    """Remove leftover partial files inside temp_dir before retrying another profile."""
    if not directory.exists():
        return
    for item in directory.iterdir():
        try:
            if item.is_dir():
                shutil.rmtree(item, ignore_errors=True)
            else:
                item.unlink(missing_ok=True)
        except OSError:
            pass


def _run_ytdlp_download(
    url: str,
    format_id: str,
    temp_dir: Path,
    settings: Settings,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> DownloadedMedia:
    platform_id, platform_name = detect_platform(url)

    best_error: tuple[MediaError, Exception] | None = None
    extracted_info: dict[str, Any] | None = None

    if platform_id == "tiktok":
        cached_tiktok = _get_cached_extract_info(url)
        if cached_tiktok is not None and cached_tiktok.get("_source") == "tikwm":
            extracted_info = _download_tiktok_via_tikwm(
                url,
                format_id,
                temp_dir,
                settings,
                progress_callback=progress_callback,
                cancel_event=cancel_event,
            )

    if extracted_info is None:
        with _cookies_file_context(settings.ytdlp_cookies_b64, settings.tmp_base_dir) as cookie_file:
            profiles = _select_client_profiles(platform_id, bool(cookie_file))
            for attempt_idx, (profile, use_cookies) in enumerate(profiles):
                if cancel_event is not None and cancel_event.is_set():
                    raise DownloadCancelledError("Download cancelled.")
                if attempt_idx > 0:
                    _clear_directory_contents(temp_dir)
                ytdlp_logger = _YtDlpLogger()
                opts = _build_download_opts(
                    temp_dir,
                    format_id,
                    settings,
                    cookie_file if use_cookies else None,
                    profile,
                    progress_callback=progress_callback,
                    cancel_event=cancel_event,
                    use_proxy=(platform_id == "youtube"),
                    ytdlp_logger=ytdlp_logger,
                )
                try:
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        extracted_info = ydl.extract_info(url, download=True)
                        if not extracted_info:
                            raise MediaError(
                                "EXTRACTION_FAILED",
                                "Не удалось получить данные о видео.",
                                status_code=502,
                            )
                    break
                except (MediaError, DownloadCancelledError):
                    raise
                except Exception as exc:
                    if ytdlp_logger.saw_rate_limit:
                        raise MediaError(
                            "BOT_CHECK",
                            f"{platform_name} временно ограничил запросы с IP сервера (429). Попробуйте через минуту.",
                            status_code=429,
                        ) from exc
                    best_error = _update_best_ytdlp_error(exc, is_download=True, current_best=best_error)
            else:
                if platform_id == "tiktok":
                    _clear_directory_contents(temp_dir)
                    extracted_info = _download_tiktok_via_tikwm(
                        url,
                        format_id,
                        temp_dir,
                        settings,
                        progress_callback=progress_callback,
                        cancel_event=cancel_event,
                    )
                if extracted_info is None:
                    assert best_error is not None
                    raise best_error[0] from best_error[1]

    if cancel_event is not None and cancel_event.is_set():
        raise DownloadCancelledError("Download cancelled.")

    info = _normalize_info_dict(extracted_info or {})
    _check_duration(info, settings)
    final_path = _find_downloaded_file(temp_dir)

    if format_id != "audio_mp3":
        if progress_callback is not None and is_ffmpeg_available():
            progress_callback("merging", 99.0, None, None)
        final_path = _ensure_ios_compatible_mp4(final_path, temp_dir, cancel_event=cancel_event)

    if cancel_event is not None and cancel_event.is_set():
        raise DownloadCancelledError("Download cancelled.")

    filesize = final_path.stat().st_size
    if filesize > settings.max_filesize_bytes:
        raise MediaError(
            "DOWNLOAD_FAILED",
            f"Размер файла превышает допустимый лимит ({settings.max_filesize_mb} МБ).",
            status_code=400,
        )

    ext = final_path.suffix.lstrip(".").lower() or ("mp3" if format_id == "audio_mp3" else "mp4")
    content_type = {
        "mp4": "video/mp4",
        "mp3": "audio/mpeg",
        "m4a": "audio/mp4",
    }.get(ext, "application/octet-stream")

    resolved_platform, _ = detect_platform(url, info.get("extractor_key") or info.get("extractor"))
    title = str(info.get("title") or "ClipVault Video").strip()
    filename = _sanitize_filename(title, ext)

    return DownloadedMedia(
        file_path=final_path,
        temp_dir=temp_dir,
        filename=filename,
        content_type=content_type,
        title=title,
        platform=resolved_platform,
        ext=ext,
        filesize=filesize,
    )


async def download_media(
    url: str,
    format_id: str = "best",
    settings: Settings | None = None,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> DownloadedMedia:
    """Download media into an isolated temp directory under concurrency guard."""
    if format_id not in ALLOWED_FORMAT_IDS:
        raise MediaError(
            "DOWNLOAD_FAILED",
            f"Неподдерживаемый формат '{format_id}'.",
            status_code=400,
        )

    cfg = settings or get_settings()
    semaphore = get_download_semaphore(cfg.max_concurrent_downloads)

    try:
        await asyncio.wait_for(semaphore.acquire(), timeout=cfg.download_semaphore_timeout)
    except asyncio.TimeoutError as exc:
        raise MediaError(
            "SERVER_BUSY",
            "Сервер сейчас занят обработкой других загрузок. Повторите попытку через пару секунд.",
            status_code=503,
        ) from exc

    cfg.tmp_base_dir.mkdir(parents=True, exist_ok=True)
    try:
        free_bytes = shutil.disk_usage(cfg.tmp_base_dir).free
        if free_bytes < cfg.max_filesize_bytes * 2:
            semaphore.release()
            raise MediaError(
                "SERVER_BUSY",
                "Недостаточно свободного места на сервере. Повторите попытку позже.",
                status_code=503,
            )
    except OSError:
        pass

    temp_dir = cfg.tmp_base_dir / uuid.uuid4().hex
    temp_dir.mkdir(parents=True, exist_ok=True)
    with _ACTIVE_TEMP_DIRS_LOCK:
        _ACTIVE_TEMP_DIRS.add(temp_dir)

    effective_cancel_event = cancel_event or threading.Event()
    worker_task = asyncio.create_task(
        asyncio.to_thread(
            _run_ytdlp_download,
            url,
            format_id,
            temp_dir,
            cfg,
            progress_callback,
            effective_cancel_event,
        )
    )
    cancelled_exc: asyncio.CancelledError | None = None
    try:
        while True:
            try:
                result = await asyncio.shield(worker_task)
                if cancelled_exc is not None:
                    raise cancelled_exc
                return result
            except asyncio.CancelledError as exc:
                if worker_task.done():
                    raise
                cancelled_exc = exc
                effective_cancel_event.set()
    except BaseException:
        if worker_task.done() and not worker_task.cancelled():
            worker_task.exception()
        shutil.rmtree(temp_dir, ignore_errors=True)
        if cancelled_exc is not None:
            raise cancelled_exc
        raise
    finally:
        with _ACTIVE_TEMP_DIRS_LOCK:
            _ACTIVE_TEMP_DIRS.discard(temp_dir)
        semaphore.release()


def _latest_entry_mtime(entry: Path) -> float:
    latest = entry.stat().st_mtime
    try:
        for child in entry.rglob("*"):
            try:
                child_mtime = child.stat().st_mtime
                if child_mtime > latest:
                    latest = child_mtime
            except OSError:
                continue
    except OSError:
        pass
    return latest


def cleanup_expired_temp_dirs(
    base_dir: Path,
    ttl_seconds: int,
    protected_dirs: set[Path] | None = None,
) -> int:
    """Delete temp job directories older than ttl_seconds, skipping active/protected dirs."""
    if not base_dir.exists():
        return 0

    with _ACTIVE_TEMP_DIRS_LOCK:
        active_snapshot = set(_ACTIVE_TEMP_DIRS)
    protected = active_snapshot | (protected_dirs or set())

    now = time.time()
    removed = 0
    for entry in base_dir.iterdir():
        if entry in protected:
            continue
        try:
            if entry.is_dir():
                age = now - _latest_entry_mtime(entry)
                if age >= ttl_seconds:
                    shutil.rmtree(entry, ignore_errors=True)
                    removed += 1
            elif entry.is_file() and entry.name.startswith("clipvault_cookies_"):
                age = now - entry.stat().st_mtime
                if age >= ttl_seconds:
                    entry.unlink(missing_ok=True)
                    removed += 1
        except OSError:
            continue
    return removed
