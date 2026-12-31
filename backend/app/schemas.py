"""Pydantic request and response schemas for ClipVault API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

PlatformId = Literal[
    "tiktok",
    "youtube",
    "instagram",
    "twitter",
    "reddit",
    "vk",
    "vimeo",
    "pinterest",
    "twitch",
    "facebook",
    "other",
]

ErrorCode = Literal[
    "INVALID_URL",
    "UNSUPPORTED_URL",
    "BOT_CHECK",
    "PRIVATE_VIDEO",
    "GEO_BLOCKED",
    "TOO_LONG",
    "EXTRACTION_FAILED",
    "DOWNLOAD_FAILED",
    "SERVER_BUSY",
    "JOB_NOT_FOUND",
    "JOB_NOT_READY",
    "RATE_LIMITED",
    "UNAUTHORIZED",
]

JobMode = Literal["direct", "server_job"]
JobStatus = Literal["downloading", "merging", "ready", "failed", "cancelled"]
JobStage = Literal["downloading", "merging", "ready", "failed", "cancelled"]


class RootResponse(BaseModel):
    service: str
    docs: str
    health: str


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    yt_dlp_version: str
    ffmpeg_available: bool


class PlatformsResponse(BaseModel):
    featured: list[str]
    total_supported_note: str


class ExtractRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=4096)


class DownloadRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=4096)
    format_id: str = Field(default="best", min_length=1, max_length=64)


class VideoFormat(BaseModel):
    id: str
    label: str
    quality: str
    ext: str
    is_audio_only: bool
    filesize_approx: int | None = None


class ExtractResponse(BaseModel):
    id: str
    url: str
    title: str
    uploader: str | None = None
    platform: PlatformId
    platform_name: str
    duration: int | None = None
    thumbnail_url: str | None = None
    formats: list[VideoFormat]


class ErrorResponse(BaseModel):
    detail: str
    error_code: ErrorCode


class JobStatusResponse(BaseModel):
    job_id: str
    mode: JobMode
    status: JobStatus
    stage: JobStage
    percent: float = 0.0
    speed_bps: int | None = None
    eta_seconds: int | None = None
    detail: str | None = None
    error_code: ErrorCode | None = None
    download_token: str | None = None


class JobCancelResponse(BaseModel):
    status: Literal["cancelled"] = "cancelled"


class QuotaResponse(BaseModel):
    rate_limit_enabled: bool
    downloads_limit_per_day: int
    downloads_remaining_today: int
    downloads_reset_seconds: int = 0
    downloads_limit_per_min: int
    extracts_limit_per_min: int
