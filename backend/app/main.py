"""FastAPI application entrypoint and HTTP API routes for ClipVault."""

from __future__ import annotations

import asyncio
import contextlib
import re
import shutil
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from urllib.parse import quote

import yt_dlp
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.background import BackgroundTask

from app.config import get_settings, is_ffmpeg_available
from app.downloader import (
    DownloadedMedia,
    MediaError,
    cleanup_expired_temp_dirs,
    download_media,
    extract_info,
)
from app.schemas import (
    DownloadRequest,
    ErrorResponse,
    ExtractRequest,
    ExtractResponse,
    HealthResponse,
    PlatformsResponse,
    RootResponse,
)
from app.security import UrlValidationError, resolve_safe_redirects, validate_safe_url

FEATURED_PLATFORMS = [
    "TikTok",
    "YouTube",
    "Instagram",
    "X (Twitter)",
    "Reddit",
    "VK",
    "Vimeo",
    "Pinterest",
    "Twitch",
    "Facebook",
]


async def _ttl_cleanup_loop() -> None:
    """Periodically purge stale temp directories older than TMP_TTL_SECONDS."""
    while True:
        settings = get_settings()
        try:
            await asyncio.to_thread(
                cleanup_expired_temp_dirs,
                settings.tmp_base_dir,
                settings.tmp_ttl_seconds,
            )
        except Exception:
            pass
        await asyncio.sleep(settings.ttl_cleanup_interval_seconds)


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize temp storage and run background TTL cleaner."""
    settings = get_settings()
    settings.tmp_base_dir.mkdir(parents=True, exist_ok=True)
    cleanup_task = asyncio.create_task(_ttl_cleanup_loop())
    try:
        yield
    finally:
        cleanup_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await cleanup_task


app = FastAPI(
    title="ClipVault API",
    version="1.0.0",
    description="Video extraction and iOS-compatible MP4/MP3 streaming API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=[
        "Content-Length",
        "Content-Disposition",
        "X-Video-Title",
        "X-Video-Platform",
        "X-Media-Ext",
    ],
)


@app.exception_handler(UrlValidationError)
async def url_validation_exception_handler(
    _request: Request, exc: UrlValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content=ErrorResponse(detail=exc.detail, error_code=exc.error_code).model_dump(),
    )


@app.exception_handler(MediaError)
async def media_exception_handler(_request: Request, exc: MediaError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(detail=exc.detail, error_code=exc.error_code).model_dump(),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request, _exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content=ErrorResponse(
            detail="Некорректные параметры запроса. Проверьте переданную ссылку.",
            error_code="INVALID_URL",
        ).model_dump(),
    )


@app.get("/", response_model=RootResponse)
async def root() -> RootResponse:
    return RootResponse(
        service="clipvault-api",
        docs="/docs",
        health="/health",
    )


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.service_name,
        version=settings.version,
        yt_dlp_version=getattr(yt_dlp.version, "__version__", "unknown"),
        ffmpeg_available=is_ffmpeg_available(),
    )


@app.get("/api/v1/platforms", response_model=PlatformsResponse)
async def platforms() -> PlatformsResponse:
    return PlatformsResponse(
        featured=FEATURED_PLATFORMS,
        total_supported_note="1000+ сайтов через yt-dlp",
    )


@app.post("/api/v1/extract", response_model=ExtractResponse)
async def extract_video(payload: ExtractRequest) -> ExtractResponse:
    safe_url = await validate_safe_url(payload.url)
    safe_url = await resolve_safe_redirects(safe_url)
    return await extract_info(safe_url)


def _iter_file_chunks(file_path: Path, chunk_size: int) -> Iterator[bytes]:
    with open(file_path, "rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            yield chunk


def _build_streaming_response(media: DownloadedMedia, chunk_size: int) -> StreamingResponse:
    ascii_fallback = re.sub(r"[^\x20-\x7e]", "_", media.filename).replace('"', "'").strip()
    if not ascii_fallback or ascii_fallback.startswith("."):
        ascii_fallback = f"clipvault_media.{media.ext}"
    encoded_filename = quote(media.filename, safe="")
    content_disposition = (
        f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{encoded_filename}'
    )

    headers = {
        "Content-Length": str(media.filesize),
        "Content-Disposition": content_disposition,
        "X-Video-Title": quote(media.title, safe=""),
        "X-Video-Platform": media.platform,
        "X-Media-Ext": media.ext,
    }

    return StreamingResponse(
        _iter_file_chunks(media.file_path, chunk_size),
        media_type=media.content_type,
        headers=headers,
        background=BackgroundTask(shutil.rmtree, media.temp_dir, True),
    )


async def _handle_download(raw_url: str, format_id: str) -> StreamingResponse:
    settings = get_settings()
    safe_url = await validate_safe_url(raw_url)
    safe_url = await resolve_safe_redirects(safe_url)
    media = await download_media(safe_url, format_id=format_id, settings=settings)
    return _build_streaming_response(media, settings.stream_chunk_size)


@app.post("/api/v1/download")
async def download_post(payload: DownloadRequest) -> StreamingResponse:
    return await _handle_download(payload.url, payload.format_id)


@app.get("/api/v1/download")
async def download_get(
    url: str = Query(..., min_length=1, max_length=4096),
    format_id: str = Query(default="best", min_length=1, max_length=64),
) -> StreamingResponse:
    return await _handle_download(url, format_id)
