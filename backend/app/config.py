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


def _get_float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


def _get_bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return default


def _get_str_env(name: str) -> str | None:
    raw = os.getenv(name)
    if raw is None:
        return None
    stripped = raw.strip()
    return stripped or None


def _get_origins_env(
    name: str, default: tuple[str, ...] = ("*",)
) -> tuple[str, ...]:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    origins = tuple(item.strip() for item in raw.split(",") if item.strip())
    return origins or default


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
    download_semaphore_timeout: float = _get_float_env("DOWNLOAD_SEMAPHORE_TIMEOUT", 15.0)
    stream_chunk_size: int = 64 * 1024  # 64 KB
    ttl_cleanup_interval_seconds: int = _get_int_env("TTL_CLEANUP_INTERVAL_SECONDS", 60)
    ytdlp_cookies_b64: str | None = _get_str_env("YTDLP_COOKIES_B64")
    ytdlp_proxy: str | None = _get_str_env("YTDLP_PROXY")
    rate_limit_enabled: bool = _get_bool_env("RATE_LIMIT_ENABLED", True)
    rate_limit_extract_per_min: int = _get_int_env("RATE_LIMIT_EXTRACT_PER_MIN", 30)
    rate_limit_download_per_min: int = _get_int_env("RATE_LIMIT_DOWNLOAD_PER_MIN", 15)
    rate_limit_download_per_day: int = _get_int_env("RATE_LIMIT_DOWNLOAD_PER_DAY", 30)
    trust_cloudflare_headers: bool = _get_bool_env("TRUST_CLOUDFLARE_HEADERS", False)
    app_api_key: str | None = _get_str_env("APP_API_KEY")
    cors_allowed_origins: tuple[str, ...] = _get_origins_env("CORS_ALLOWED_ORIGINS", ("*",))
    enable_docs: bool = _get_bool_env("ENABLE_DOCS", True)
    keep_alive_enabled: bool = _get_bool_env("KEEP_ALIVE_ENABLED", True)
    keep_alive_url: str | None = (
        _get_str_env("KEEP_ALIVE_URL") or _get_str_env("RENDER_EXTERNAL_URL")
    )
    keep_alive_interval_seconds: float = _get_float_env(
        "KEEP_ALIVE_INTERVAL_SECONDS", 600.0
    )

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
        download_semaphore_timeout=_get_float_env("DOWNLOAD_SEMAPHORE_TIMEOUT", 15.0),
        ttl_cleanup_interval_seconds=_get_int_env("TTL_CLEANUP_INTERVAL_SECONDS", 60),
        ytdlp_cookies_b64=_get_str_env("YTDLP_COOKIES_B64"),
        ytdlp_proxy=_get_str_env("YTDLP_PROXY"),
        rate_limit_enabled=_get_bool_env("RATE_LIMIT_ENABLED", True),
        rate_limit_extract_per_min=_get_int_env("RATE_LIMIT_EXTRACT_PER_MIN", 30),
        rate_limit_download_per_min=_get_int_env("RATE_LIMIT_DOWNLOAD_PER_MIN", 15),
        rate_limit_download_per_day=_get_int_env("RATE_LIMIT_DOWNLOAD_PER_DAY", 30),
        trust_cloudflare_headers=_get_bool_env("TRUST_CLOUDFLARE_HEADERS", False),
        app_api_key=_get_str_env("APP_API_KEY"),
        cors_allowed_origins=_get_origins_env("CORS_ALLOWED_ORIGINS", ("*",)),
        enable_docs=_get_bool_env("ENABLE_DOCS", True),
        keep_alive_enabled=_get_bool_env("KEEP_ALIVE_ENABLED", True),
        keep_alive_url=(
            _get_str_env("KEEP_ALIVE_URL") or _get_str_env("RENDER_EXTERNAL_URL")
        ),
        keep_alive_interval_seconds=_get_float_env(
            "KEEP_ALIVE_INTERVAL_SECONDS", 600.0
        ),
    )


def is_ffmpeg_available() -> bool:
    """Check whether the ffmpeg binary is available in PATH."""
    return shutil.which("ffmpeg") is not None


def is_ffprobe_available() -> bool:
    """Check whether the ffprobe binary is available in PATH."""
    return shutil.which("ffprobe") is not None
