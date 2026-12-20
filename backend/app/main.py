"""FastAPI application entrypoint and HTTP API routes for ClipVault."""

from __future__ import annotations

import asyncio
import contextlib
import re
import shutil
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from urllib.parse import quote

import httpx
import yt_dlp
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.background import BackgroundTask

from app.config import get_settings, is_ffmpeg_available
from app.downloader import (
    ALLOWED_FORMAT_IDS,
    DownloadedMedia,
    MediaError,
    cleanup_expired_temp_dirs,
    download_media,
    extract_info,
    resolve_direct_mp4_stream,
)
from app.jobs import job_manager
from app.schemas import (
    DownloadRequest,
    ErrorResponse,
    ExtractRequest,
    ExtractResponse,
    HealthResponse,
    JobCancelResponse,
    JobStatusResponse,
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
    """Periodically purge stale temp directories and expired jobs older than TMP_TTL_SECONDS."""
    while True:
        settings = get_settings()
        try:
            await asyncio.to_thread(
                cleanup_expired_temp_dirs,
                settings.tmp_base_dir,
                settings.tmp_ttl_seconds,
            )
            job_manager.cleanup_expired_jobs(settings.tmp_ttl_seconds)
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
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=[
        "Content-Length",
        "Content-Disposition",
        "X-Video-Title",
        "X-Video-Platform",
        "X-Media-Ext",
        "X-Stream-Mode",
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


def _build_media_headers(
    *,
    filename: str,
    title: str,
    platform: str,
    ext: str,
    content_length: int | str | None = None,
    stream_mode: str | None = None,
) -> dict[str, str]:
    ascii_fallback = re.sub(r"[^\x20-\x7e]", "_", filename).replace('"', "'").strip()
    if not ascii_fallback or ascii_fallback.startswith("."):
        ascii_fallback = f"clipvault_media.{ext}"
    encoded_filename = quote(filename, safe="")
    content_disposition = (
        f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{encoded_filename}'
    )

    headers: dict[str, str] = {
        "Content-Disposition": content_disposition,
        "X-Video-Title": quote(title, safe=""),
        "X-Video-Platform": platform,
        "X-Media-Ext": ext,
    }
    if content_length is not None:
        headers["Content-Length"] = str(content_length)
    if stream_mode is not None:
        headers["X-Stream-Mode"] = stream_mode
    return headers


def _build_streaming_response(
    media: DownloadedMedia,
    chunk_size: int,
    *,
    background_task: BackgroundTask | None = None,
    stream_mode: str | None = None,
) -> StreamingResponse:
    headers = _build_media_headers(
        filename=media.filename,
        title=media.title,
        platform=media.platform,
        ext=media.ext,
        content_length=media.filesize,
        stream_mode=stream_mode,
    )

    return StreamingResponse(
        _iter_file_chunks(media.file_path, chunk_size),
        media_type=media.content_type,
        headers=headers,
        background=background_task or BackgroundTask(shutil.rmtree, media.temp_dir, True),
    )


async def _handle_download(raw_url: str, format_id: str) -> StreamingResponse:
    settings = get_settings()
    safe_url = await validate_safe_url(raw_url)
    safe_url = await resolve_safe_redirects(safe_url)

    direct = await resolve_direct_mp4_stream(
        safe_url,
        format_id=format_id,
        settings=settings,
        extract_if_missing=False,
    )
    if direct is not None:
        client = httpx.AsyncClient(
            follow_redirects=True,
            timeout=httpx.Timeout(connect=15.0, read=60.0, write=30.0, pool=15.0),
        )
        upstream_resp: httpx.Response | None = None
        try:
            req = client.build_request("GET", direct.stream_url, headers=direct.headers)
            upstream_resp = await client.send(req, stream=True)
        except httpx.HTTPError:
            await client.aclose()
            upstream_resp = None
        except Exception:
            await client.aclose()
            raise

        if upstream_resp is not None and upstream_resp.status_code in (200, 206):
            upstream_cl = upstream_resp.headers.get("content-length")
            content_length = upstream_cl if upstream_cl and upstream_cl.isdigit() else None
            headers = _build_media_headers(
                filename=direct.filename,
                title=direct.title,
                platform=direct.platform,
                ext=direct.ext,
                content_length=content_length,
                stream_mode="direct-proxy",
            )

            async def _iter_upstream_chunks() -> AsyncIterator[bytes]:
                try:
                    async for chunk in upstream_resp.aiter_bytes(
                        chunk_size=settings.stream_chunk_size
                    ):
                        if chunk:
                            yield chunk
                finally:
                    await upstream_resp.aclose()
                    await client.aclose()

            return StreamingResponse(
                _iter_upstream_chunks(),
                media_type=direct.content_type,
                headers=headers,
            )

        if upstream_resp is not None:
            await upstream_resp.aclose()
            await client.aclose()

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


@app.post("/api/v1/jobs", response_model=JobStatusResponse)
async def create_download_job(payload: DownloadRequest) -> JobStatusResponse:
    if payload.format_id not in ALLOWED_FORMAT_IDS:
        raise MediaError(
            "DOWNLOAD_FAILED",
            f"Неподдерживаемый формат '{payload.format_id}'.",
            status_code=400,
        )

    settings = get_settings()
    safe_url = await validate_safe_url(payload.url)
    safe_url = await resolve_safe_redirects(safe_url)

    direct = await resolve_direct_mp4_stream(
        safe_url,
        format_id=payload.format_id,
        settings=settings,
        extract_if_missing=True,
    )
    if direct is not None:
        return JobStatusResponse(
            job_id="direct",
            mode="direct",
            status="ready",
            stage="ready",
            percent=100.0,
        )

    record = job_manager.create_job(safe_url, payload.format_id, settings)
    return record.to_response()


@app.get("/api/v1/jobs/{job_id}", response_model=JobStatusResponse)
async def get_download_job(job_id: str) -> JobStatusResponse | JSONResponse:
    status = job_manager.get_status(job_id)
    if status is None:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                detail="Задача загрузки не найдена.",
                error_code="JOB_NOT_FOUND",
            ).model_dump(),
        )
    return status


@app.get("/api/v1/jobs/{job_id}/file", response_model=None)
async def download_job_file(job_id: str) -> StreamingResponse | JSONResponse:
    state, media = job_manager.acquire_file_for_streaming(job_id)
    if state == "not_ready":
        return JSONResponse(
            status_code=409,
            content=ErrorResponse(
                detail="Файл ещё обрабатывается на сервере.",
                error_code="JOB_NOT_READY",
            ).model_dump(),
        )
    if state == "not_found" or media is None:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                detail="Задача загрузки или файл не найдены.",
                error_code="JOB_NOT_FOUND",
            ).model_dump(),
        )

    settings = get_settings()
    return _build_streaming_response(
        media,
        settings.stream_chunk_size,
        background_task=BackgroundTask(
            job_manager.finalize_streamed_job, job_id, media.temp_dir
        ),
        stream_mode="server-job",
    )


@app.delete("/api/v1/jobs/{job_id}", response_model=JobCancelResponse)
async def cancel_download_job(job_id: str) -> JobCancelResponse | JSONResponse:
    cancelled = job_manager.cancel_job(job_id)
    if not cancelled:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                detail="Задача загрузки не найдена.",
                error_code="JOB_NOT_FOUND",
            ).model_dump(),
        )
    return JobCancelResponse(status="cancelled")
