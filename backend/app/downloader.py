"""Media extraction, iOS-compatible MP4 transcoding/remuxing, and temp cleanup."""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlsplit

import yt_dlp

from app.config import Settings, get_settings, is_ffmpeg_available, is_ffprobe_available
from app.schemas import ExtractResponse, PlatformId, VideoFormat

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

_YOUTUBE_CLIENT_PROFILES: tuple[dict[str, Any] | None, ...] = (
    None,
    {"youtube": {"player_client": ["tv_embedded", "web"]}},
    {"youtube": {"player_client": ["android_vr", "ios"]}},
)

_download_semaphore: asyncio.Semaphore | None = None
_semaphore_limit: int | None = None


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
def _cookies_file_context(cookies_b64: str | None) -> Iterator[str | None]:
    """Decode YTDLP_COOKIES_B64 into a restricted temporary file if configured."""
    if not cookies_b64:
        yield None
        return

    try:
        decoded = base64.b64decode(cookies_b64.strip(), validate=True)
    except (binascii.Error, ValueError):
        yield None
        return

    fd, tmp_path = tempfile.mkstemp(prefix="clipvault_cookies_", suffix=".txt")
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
        "429",
        "too many requests",
        "sign in to confirm",
        "cookies",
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
    """Ensure extracted media does not exceed MAX_DURATION_SECONDS."""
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


def _run_ytdlp_extract(url: str, settings: Settings) -> dict[str, Any]:
    """Synchronously extract video info with YouTube client profile fallbacks."""
    platform_id, _ = detect_platform(url)
    profiles = _YOUTUBE_CLIENT_PROFILES if platform_id == "youtube" else (None,)

    last_exc: Exception | None = None
    with _cookies_file_context(settings.ytdlp_cookies_b64) as cookie_file:
        for profile in profiles:
            ydl_opts: dict[str, Any] = {
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                "skip_download": True,
                "socket_timeout": 20,
            }
            if cookie_file:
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
                return _normalize_info_dict(info)
            except MediaError:
                raise
            except Exception as exc:
                last_exc = exc
                mapped = _map_ytdlp_error(exc, is_download=False)
                # Do not retry other client profiles for definitively unsupported/private links
                if mapped.error_code in {"UNSUPPORTED_URL", "PRIVATE_VIDEO"}:
                    raise mapped from exc

    assert last_exc is not None
    raise _map_ytdlp_error(last_exc, is_download=False) from last_exc


async def extract_info(url: str, settings: Settings | None = None) -> ExtractResponse:
    """Extract normalized video metadata and curated formats for the given URL."""
    cfg = settings or get_settings()
    info = await asyncio.to_thread(_run_ytdlp_extract, url, cfg)

    duration = _check_duration(info, cfg)
    platform_id, platform_name = detect_platform(url, info.get("extractor_key") or info.get("extractor"))

    video_id = str(info.get("id") or uuid.uuid4().hex[:12])
    title = str(info.get("title") or "ClipVault Video").strip()
    uploader = info.get("uploader") or info.get("channel") or info.get("creator")
    thumbnail_url = info.get("thumbnail")
    formats = build_curated_formats(info, duration)

    return ExtractResponse(
        id=video_id,
        url=str(info.get("webpage_url") or url),
        title=title,
        uploader=str(uploader) if uploader else None,
        platform=platform_id,
        platform_name=platform_name,
        duration=duration,
        thumbnail_url=str(thumbnail_url) if thumbnail_url else None,
        formats=formats,
    )


def _sanitize_filename(title: str, ext: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", title).strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        cleaned = "clipvault_media"
    return f"{cleaned[:100]}.{ext}"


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


def _ensure_ios_compatible_mp4(file_path: Path, temp_dir: Path) -> Path:
    """Guarantee H.264 + AAC MP4 with +faststart moov atom when ffmpeg is available."""
    if not is_ffmpeg_available():
        return file_path

    vcodec, acodec = _probe_codecs(file_path)
    is_mp4 = file_path.suffix.lower() == ".mp4"
    video_ok = vcodec == "h264"
    audio_ok = acodec in (None, "aac")

    target_path = temp_dir / f"{file_path.stem}_ios.mp4"

    if is_mp4 and video_ok and audio_ok:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(file_path),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(target_path),
        ]
    elif video_ok:
        audio_args = ["-c:a", "copy"] if audio_ok else ["-c:a", "aac", "-b:a", "128k"]
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(file_path),
            "-c:v",
            "copy",
            *audio_args,
            "-movflags",
            "+faststart",
            str(target_path),
        ]
    else:
        audio_args = ["-c:a", "copy"] if audio_ok else ["-c:a", "aac", "-b:a", "128k"]
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(file_path),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            *audio_args,
            "-movflags",
            "+faststart",
            str(target_path),
        ]

    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=True)
    except subprocess.SubprocessError:
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        return file_path

    if target_path.exists() and target_path.stat().st_size > 0:
        if file_path.exists() and file_path != target_path:
            file_path.unlink(missing_ok=True)
        return target_path

    return file_path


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


def _build_download_opts(
    temp_dir: Path,
    format_id: str,
    settings: Settings,
    cookie_file: str | None,
    profile: dict[str, Any] | None,
) -> dict[str, Any]:
    ffmpeg_ok = is_ffmpeg_available()
    def _duration_match_filter(info_dict: dict[str, Any], *, incomplete: bool = False) -> str | None:
        _check_duration(info_dict, settings)
        return None

    opts: dict[str, Any] = {
        "outtmpl": str(temp_dir / "%(id)s.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "restrictfilenames": True,
        "max_filesize": settings.max_filesize_bytes,
        "match_filter": _duration_match_filter,
        "socket_timeout": 30,
        "retries": 2,
    }
    if cookie_file:
        opts["cookiefile"] = cookie_file
    if profile is not None:
        opts["extractor_args"] = profile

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
        if ffmpeg_ok:
            if format_id in height_caps:
                h = height_caps[format_id]
                opts["format"] = (
                    f"bv*[vcodec^=avc1][height<={h}]+ba[acodec^=mp4a]/"
                    f"b[ext=mp4][vcodec^=avc1][height<={h}]/"
                    f"bv*[height<={h}]+ba/b[height<={h}]/b"
                )
            else:
                opts["format"] = (
                    "bv*[vcodec^=avc1]+ba[acodec^=mp4a]/"
                    "b[ext=mp4][vcodec^=avc1]/"
                    "bv*+ba/b"
                )
            opts["merge_output_format"] = "mp4"
            opts["postprocessor_args"] = {"ffmpeg": ["-movflags", "+faststart"]}
        else:
            # Progressive single-stream fallback when ffmpeg is unavailable locally
            if format_id in height_caps:
                h = height_caps[format_id]
                opts["format"] = (
                    f"b[ext=mp4][vcodec^=avc1][height<={h}]/"
                    f"b[ext=mp4][height<={h}]/b[height<={h}]/b"
                )
            else:
                opts["format"] = "b[ext=mp4][vcodec^=avc1]/b[ext=mp4]/b"

    return opts


def _run_ytdlp_download(
    url: str,
    format_id: str,
    temp_dir: Path,
    settings: Settings,
) -> DownloadedMedia:
    platform_id, _ = detect_platform(url)
    profiles = _YOUTUBE_CLIENT_PROFILES if platform_id == "youtube" else (None,)

    last_exc: Exception | None = None
    extracted_info: dict[str, Any] | None = None

    with _cookies_file_context(settings.ytdlp_cookies_b64) as cookie_file:
        for profile in profiles:
            opts = _build_download_opts(temp_dir, format_id, settings, cookie_file, profile)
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
            except MediaError:
                raise
            except Exception as exc:
                last_exc = exc
                mapped = _map_ytdlp_error(exc, is_download=True)
                if mapped.error_code in {"UNSUPPORTED_URL", "PRIVATE_VIDEO"}:
                    raise mapped from exc
        else:
            assert last_exc is not None
            raise _map_ytdlp_error(last_exc, is_download=True) from last_exc

    info = _normalize_info_dict(extracted_info or {})
    _check_duration(info, settings)
    final_path = _find_downloaded_file(temp_dir)

    if format_id != "audio_mp3":
        final_path = _ensure_ios_compatible_mp4(final_path, temp_dir)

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
    temp_dir = cfg.tmp_base_dir / uuid.uuid4().hex
    temp_dir.mkdir(parents=True, exist_ok=True)

    try:
        return await asyncio.to_thread(_run_ytdlp_download, url, format_id, temp_dir, cfg)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
    finally:
        semaphore.release()


def cleanup_expired_temp_dirs(base_dir: Path, ttl_seconds: int) -> int:
    """Delete temp job directories older than ttl_seconds. Returns count removed."""
    if not base_dir.exists():
        return 0

    now = time.time()
    removed = 0
    for entry in base_dir.iterdir():
        if not entry.is_dir():
            continue
        try:
            age = now - entry.stat().st_mtime
            if age >= ttl_seconds:
                shutil.rmtree(entry, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    return removed
