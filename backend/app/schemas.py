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
    "TOO_LONG",
    "EXTRACTION_FAILED",
    "DOWNLOAD_FAILED",
    "SERVER_BUSY",
]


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
