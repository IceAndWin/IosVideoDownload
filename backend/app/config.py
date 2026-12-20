"""Application configuration and environment settings."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path


def _get_int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings loaded from environment variables."""

    service_name: str = "clipvault-api"
    version: str = "1.0.0"
    max_duration_seconds: int = _get_int_env("MAX_DURATION_SECONDS", 1200)
    max_filesize_mb: int = _get_int_env("MAX_FILESIZE_MB", 200)
    tmp_ttl_seconds: int = _get_int_env("TMP_TTL_SECONDS", 900)
    tmp_base_dir: Path = Path(os.getenv("TMP_BASE_DIR", "/tmp/clipvault"))
    max_concurrent_downloads: int = _get_int_env("MAX_CONCURRENT_DOWNLOADS", 2)
    download_semaphore_timeout: float = float(os.getenv("DOWNLOAD_SEMAPHORE_TIMEOUT", "15.0"))
    stream_chunk_size: int = 64 * 1024  # 64 KB
    ttl_cleanup_interval_seconds: int = _get_int_env("TTL_CLEANUP_INTERVAL_SECONDS", 60)
    ytdlp_cookies_b64: str | None = os.getenv("YTDLP_COOKIES_B64") or None

    @property
    def max_filesize_bytes(self) -> int:
        return self.max_filesize_mb * 1024 * 1024


def get_settings() -> Settings:
    """Return current Settings instance reading fresh env overrides if needed."""
    return Settings(
        max_duration_seconds=_get_int_env("MAX_DURATION_SECONDS", 1200),
        max_filesize_mb=_get_int_env("MAX_FILESIZE_MB", 200),
        tmp_ttl_seconds=_get_int_env("TMP_TTL_SECONDS", 900),
        tmp_base_dir=Path(os.getenv("TMP_BASE_DIR", "/tmp/clipvault")),
        max_concurrent_downloads=_get_int_env("MAX_CONCURRENT_DOWNLOADS", 2),
        download_semaphore_timeout=float(os.getenv("DOWNLOAD_SEMAPHORE_TIMEOUT", "15.0")),
        ttl_cleanup_interval_seconds=_get_int_env("TTL_CLEANUP_INTERVAL_SECONDS", 60),
        ytdlp_cookies_b64=os.getenv("YTDLP_COOKIES_B64") or None,
    )


def is_ffmpeg_available() -> bool:
    """Check whether the ffmpeg binary is available in PATH."""
    return shutil.which("ffmpeg") is not None


def is_ffprobe_available() -> bool:
    """Check whether the ffprobe binary is available in PATH."""
    return shutil.which("ffprobe") is not None
