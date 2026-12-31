"""FastAPI application entrypoint and HTTP API routes for ClipVault."""

from __future__ import annotations

import asyncio
import contextlib
import functools
import hmac
import logging
import re
import shutil
import uuid
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

import anyio
import httpx
import yt_dlp
from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from starlette.types import Send

from app.config import Settings, get_settings, is_ffmpeg_available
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
from app.rate_limit import (
    RateLimitExceededError,
    enforce_download_rate_limit,
    enforce_extract_rate_limit,
    get_client_ip,
    get_daily_download_quota,
)
from app.schemas import (
    DownloadRequest,
    ErrorResponse,
    ExtractRequest,
    ExtractResponse,
    HealthResponse,
    JobCancelResponse,
    JobStatusResponse,
    PlatformsResponse,
    QuotaResponse,
    RootResponse,
)
from app.security import (
    UrlValidationError,
    resolve_safe_redirects,
    validate_safe_url,
    validate_strict_url,
)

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
            protected = job_manager.active_temp_dirs()
            await asyncio.to_thread(
                cleanup_expired_temp_dirs,
                settings.tmp_base_dir,
                settings.tmp_ttl_seconds,
                protected,
            )
            await asyncio.to_thread(
                job_manager.cleanup_expired_jobs,
                settings.tmp_ttl_seconds,
            )
        except Exception as exc:
            logger.warning("TTL cleanup error: %s", exc)
        await asyncio.sleep(settings.ttl_cleanup_interval_seconds)


logger = logging.getLogger("clipvault")
WEB_DIR = Path(__file__).resolve().parent / "web"
WEB_INDEX_FILE = WEB_DIR / "index.html"
_MAX_REQUEST_BODY_BYTES = 64 * 1024
_DIRECT_PROXY_SEMAPHORE = asyncio.Semaphore(8)

_WEB_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' https: http: data:; "
    "connect-src 'self'; "
    "manifest-src 'self'; "
    "worker-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'"
)


def _build_keep_alive_target(raw_url: str | None) -> str | None:
    """Normalize a keep-alive base URL to a concrete /health ping URL."""
    if not raw_url:
        return None
    trimmed = raw_url.strip()
    if not trimmed:
        return None
    parts = urlsplit(trimmed)
    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
        return None
    path = parts.path.rstrip("/")
    if path in {"", "/health"}:
        return urlunsplit((parts.scheme, parts.netloc, "/health", "", ""))
    return trimmed


async def _keep_alive_loop(target_url: str, interval_seconds: float) -> None:
    """Periodically ping the public /health endpoint to prevent free-tier idle spin-down."""
    effective_interval = interval_seconds if interval_seconds > 0 else 600.0
    logger.info("Keep-alive loop started: target=%s interval=%.1fs", target_url, effective_interval)
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(connect=10.0, read=15.0, write=10.0, pool=10.0),
        follow_redirects=True,
    ) as client:
        while True:
            await asyncio.sleep(effective_interval)
            try:
                response = await client.get(
                    target_url,
                    headers={"User-Agent": "clipvault-keepalive/1.0"},
                )
                logger.info(
                    "Keep-alive ping %s -> %s",
                    target_url,
                    response.status_code,
                )
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("Keep-alive ping failed for %s: %s", target_url, exc)


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize temp storage, background TTL cleaner, and optional keep-alive pinger."""
    settings = get_settings()
    settings.tmp_base_dir.mkdir(parents=True, exist_ok=True)
    cleanup_task = asyncio.create_task(_ttl_cleanup_loop())

    keep_alive_task: asyncio.Task[None] | None = None
    keep_alive_target = (
        _build_keep_alive_target(settings.keep_alive_url)
        if settings.keep_alive_enabled
        else None
    )
    if keep_alive_target is not None:
        keep_alive_task = asyncio.create_task(
            _keep_alive_loop(keep_alive_target, settings.keep_alive_interval_seconds)
        )

    try:
        yield
    finally:
        cleanup_task.cancel()
        if keep_alive_task is not None:
            keep_alive_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await cleanup_task
        if keep_alive_task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await keep_alive_task
        job_manager.clear_all()


class _SafeStreamingResponse(StreamingResponse):
    """StreamingResponse that guarantees iterator closure on client disconnect."""

    async def stream_response(self, send: Send) -> None:
        try:
            await super().stream_response(send)
        finally:
            aclose = getattr(self.body_iterator, "aclose", None)
            if callable(aclose):
                with anyio.CancelScope(shield=True):
                    await aclose()


async def _stream_file_chunks(
    file_path: Path,
    chunk_size: int,
    cleanup_fn: Callable[[], None] | None = None,
) -> AsyncIterator[bytes]:
    """Stream file in bounded chunks and guarantee handle + single temp cleanup on exit."""
    handle = await asyncio.to_thread(open, file_path, "rb")
    cleaned_up = False
    try:
        while True:
            chunk = await asyncio.to_thread(handle.read, chunk_size)
            if not chunk:
                break
            yield chunk
    finally:
        with anyio.CancelScope(shield=True):
            try:
                await asyncio.to_thread(handle.close)
            finally:
                if cleanup_fn is not None and not cleaned_up:
                    cleaned_up = True
                    await asyncio.to_thread(cleanup_fn)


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
    cleanup_fn: Callable[[], None] | None = None,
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
    effective_cleanup = cleanup_fn or functools.partial(
        shutil.rmtree, media.temp_dir, True
    )
    return _SafeStreamingResponse(
        _stream_file_chunks(
            media.file_path,
            chunk_size,
            cleanup_fn=effective_cleanup,
        ),
        media_type=media.content_type,
        headers=headers,
    )


_DIRECT_PROXY_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_DIRECT_PROXY_MAX_REDIRECTS = 5


def _origin_of(url: str) -> tuple[str, str, int]:
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()
    port = parts.port or (443 if scheme == "https" else 80)
    return (scheme, host, port)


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
            follow_redirects=False,
            timeout=httpx.Timeout(connect=15.0, read=60.0, write=30.0, pool=15.0),
        )
        upstream_resp: httpx.Response | None = None
        current_url = direct.stream_url
        req_headers = dict(direct.headers)
        try:
            for _ in range(_DIRECT_PROXY_MAX_REDIRECTS + 1):
                req = client.build_request("GET", current_url, headers=req_headers)
                upstream_resp = await client.send(req, stream=True)
                if upstream_resp.status_code not in _DIRECT_PROXY_REDIRECT_STATUSES:
                    break

                location = upstream_resp.headers.get("location")
                await upstream_resp.aclose()
                upstream_resp = None
                if not location:
                    break

                next_url = urljoin(current_url, location)
                validated_next_url = await validate_strict_url(next_url)
                if _origin_of(validated_next_url) != _origin_of(current_url):
                    req_headers = {
                        k: v
                        for k, v in req_headers.items()
                        if k.lower() not in {"cookie", "authorization"}
                    }
                current_url = validated_next_url
        except UrlValidationError:
            if upstream_resp is not None:
                await upstream_resp.aclose()
            if not client.is_closed:
                await client.aclose()
            raise
        except httpx.HTTPError:
            if upstream_resp is not None:
                await upstream_resp.aclose()
            if not client.is_closed:
                await client.aclose()
            upstream_resp = None
        except Exception:
            if upstream_resp is not None:
                await upstream_resp.aclose()
            if not client.is_closed:
                await client.aclose()
            raise

        if upstream_resp is not None and upstream_resp.status_code == 200:
            upstream_cl = upstream_resp.headers.get("content-length")
            content_length = (
                upstream_cl if upstream_cl and upstream_cl.isdigit() else None
            )
            if content_length is not None and int(content_length) > settings.max_filesize_bytes:
                with anyio.CancelScope(shield=True):
                    try:
                        await upstream_resp.aclose()
                    finally:
                        if not client.is_closed:
                            await client.aclose()
                raise MediaError(
                    "DOWNLOAD_FAILED",
                    f"Размер файла превышает допустимый лимит ({settings.max_filesize_mb} МБ).",
                    status_code=400,
                )

            headers = _build_media_headers(
                filename=direct.filename,
                title=direct.title,
                platform=direct.platform,
                ext=direct.ext,
                content_length=content_length,
                stream_mode="direct-proxy",
            )
            max_bytes = settings.max_filesize_bytes

            async def _iter_upstream_chunks() -> AsyncIterator[bytes]:
                bytes_streamed = 0
                async with _DIRECT_PROXY_SEMAPHORE:
                    try:
                        async for chunk in upstream_resp.aiter_bytes(
                            chunk_size=settings.stream_chunk_size
                        ):
                            if not chunk:
                                continue
                            bytes_streamed += len(chunk)
                            if bytes_streamed > max_bytes:
                                raise RuntimeError("Upstream stream exceeded MAX_FILESIZE_MB")
                            yield chunk
                    finally:
                        with anyio.CancelScope(shield=True):
                            try:
                                await upstream_resp.aclose()
                            finally:
                                if not client.is_closed:
                                    await client.aclose()

            return _SafeStreamingResponse(
                _iter_upstream_chunks(),
                media_type=direct.content_type,
                headers=headers,
            )

        if upstream_resp is not None:
            await upstream_resp.aclose()
        if not client.is_closed:
            await client.aclose()

    media = await download_media(safe_url, format_id=format_id, settings=settings)
    return _build_streaming_response(media, settings.stream_chunk_size)


def create_app(initial_settings: Settings | None = None) -> FastAPI:
    """Create and configure the ClipVault FastAPI application."""
    startup_settings = initial_settings or get_settings()

    fastapi_app = FastAPI(
        title="ClipVault API",
        version=startup_settings.version,
        description="Video extraction and iOS-compatible MP4/MP3 streaming API",
        docs_url="/docs" if startup_settings.enable_docs else None,
        redoc_url="/redoc" if startup_settings.enable_docs else None,
        openapi_url="/openapi.json" if startup_settings.enable_docs else None,
        lifespan=lifespan,
    )

    @fastapi_app.middleware("http")
    async def security_and_auth_middleware(
        request: Request, call_next: Callable[[Request], asyncio.Future[Response]]
    ) -> Response:
        request_id = uuid.uuid4().hex[:12]
        runtime_settings = get_settings()
        expected_key = runtime_settings.app_api_key

        is_protected_api = (
            request.url.path == "/api/v1"
            or request.url.path.startswith("/api/v1/")
        )
        raw_cl = request.headers.get("content-length")
        if (
            request.method in {"POST", "PUT", "PATCH"}
            and raw_cl
            and raw_cl.isdigit()
            and int(raw_cl) > _MAX_REQUEST_BODY_BYTES
        ):
            response = JSONResponse(
                status_code=413,
                content=ErrorResponse(
                    detail="Слишком большой размер запроса.",
                    error_code="INVALID_URL",
                ).model_dump(),
            )
        elif expected_key and is_protected_api and request.method != "OPTIONS":
            provided_key = request.headers.get("x-api-key") or ""
            if not hmac.compare_digest(
                provided_key.encode("utf-8"),
                expected_key.encode("utf-8"),
            ):
                response: Response = JSONResponse(
                    status_code=401,
                    content=ErrorResponse(
                        detail="Требуется действительный API-ключ.",
                        error_code="UNAUTHORIZED",
                    ).model_dump(),
                )
            else:
                response = await call_next(request)
        else:
            response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Request-ID"] = request_id
        if is_protected_api:
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    # Registered after http middleware so CORSMiddleware runs outermost for preflight & errors
    fastapi_app.add_middleware(
        CORSMiddleware,
        allow_origins=list(startup_settings.cors_allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "HEAD", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=[
            "Content-Length",
            "Content-Disposition",
            "X-Video-Title",
            "X-Video-Platform",
            "X-Media-Ext",
            "X-Stream-Mode",
            "X-Request-ID",
            "Retry-After",
        ],
    )

    @fastapi_app.exception_handler(UrlValidationError)
    async def url_validation_exception_handler(
        _request: Request, exc: UrlValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content=ErrorResponse(
                detail=exc.detail, error_code=exc.error_code
            ).model_dump(),
        )

    @fastapi_app.exception_handler(MediaError)
    async def media_exception_handler(
        _request: Request, exc: MediaError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(
                detail=exc.detail, error_code=exc.error_code
            ).model_dump(),
        )

    @fastapi_app.exception_handler(RateLimitExceededError)
    async def rate_limit_exception_handler(
        _request: Request, exc: RateLimitExceededError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=429,
            headers={"Retry-After": str(exc.retry_after)},
            content=ErrorResponse(
                detail=exc.detail,
                error_code=exc.error_code,
            ).model_dump(),
        )

    @fastapi_app.exception_handler(RequestValidationError)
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

    def _serve_web_file(
        file_path: Path,
        media_type: str,
        *,
        cache_control: str = "public, max-age=86400",
        extra_headers: dict[str, str] | None = None,
    ) -> Response:
        if not file_path.is_file():
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        headers = {"Cache-Control": cache_control}
        if extra_headers:
            headers.update(extra_headers)
        return FileResponse(file_path, media_type=media_type, headers=headers)

    def _serve_web_index(*, vary_accept: bool = False) -> Response:
        extra = {
            "Content-Security-Policy": _WEB_CSP,
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Cross-Origin-Opener-Policy": "same-origin",
        }
        if vary_accept:
            extra["Vary"] = "Accept"
        return _serve_web_file(
            WEB_INDEX_FILE,
            "text/html; charset=utf-8",
            cache_control="no-cache",
            extra_headers=extra,
        )

    @fastapi_app.api_route("/", methods=["GET", "HEAD"], response_model=None)
    async def root(request: Request) -> Response:
        accept = (request.headers.get("accept") or "").lower()
        if "text/html" in accept and WEB_INDEX_FILE.is_file():
            return _serve_web_index(vary_accept=True)
        return JSONResponse(
            content=RootResponse(
                service="clipvault-api",
                docs="/docs" if startup_settings.enable_docs else "",
                health="/health",
            ).model_dump(),
            headers={"Vary": "Accept"},
        )

    @fastapi_app.api_route("/app", methods=["GET", "HEAD"], response_model=None)
    async def web_app() -> Response:
        return _serve_web_index()

    @fastapi_app.api_route("/manifest.webmanifest", methods=["GET", "HEAD"], response_model=None)
    async def web_manifest() -> Response:
        return _serve_web_file(
            WEB_DIR / "manifest.webmanifest",
            "application/manifest+json",
            cache_control="public, max-age=3600",
        )

    @fastapi_app.api_route("/sw.js", methods=["GET", "HEAD"], response_model=None)
    async def web_service_worker() -> Response:
        return _serve_web_file(
            WEB_DIR / "sw.js",
            "application/javascript; charset=utf-8",
            cache_control="no-cache",
        )

    @fastapi_app.api_route("/styles.css", methods=["GET", "HEAD"], response_model=None)
    async def web_styles() -> Response:
        return _serve_web_file(
            WEB_DIR / "styles.css",
            "text/css; charset=utf-8",
            cache_control="no-cache",
            extra_headers={"Cross-Origin-Resource-Policy": "same-origin"},
        )

    @fastapi_app.api_route("/app.js", methods=["GET", "HEAD"], response_model=None)
    async def web_script() -> Response:
        return _serve_web_file(
            WEB_DIR / "app.js",
            "application/javascript; charset=utf-8",
            cache_control="no-cache",
            extra_headers={"Cross-Origin-Resource-Policy": "same-origin"},
        )

    @fastapi_app.api_route("/apple-touch-icon.png", methods=["GET", "HEAD"], response_model=None)
    async def apple_touch_icon() -> Response:
        return _serve_web_file(WEB_DIR / "apple-touch-icon.png", "image/png")

    @fastapi_app.api_route("/icon-192.png", methods=["GET", "HEAD"], response_model=None)
    async def icon_192() -> Response:
        return _serve_web_file(WEB_DIR / "icon-192.png", "image/png")

    @fastapi_app.api_route("/icon-512.png", methods=["GET", "HEAD"], response_model=None)
    async def icon_512() -> Response:
        return _serve_web_file(WEB_DIR / "icon-512.png", "image/png")

    @fastapi_app.api_route("/favicon.png", methods=["GET", "HEAD"], response_model=None)
    async def favicon_png() -> Response:
        return _serve_web_file(WEB_DIR / "favicon.png", "image/png")

    @fastapi_app.api_route("/robots.txt", methods=["GET", "HEAD"], response_model=None)
    async def web_robots() -> Response:
        return _serve_web_file(
            WEB_DIR / "robots.txt",
            "text/plain; charset=utf-8",
            cache_control="public, max-age=3600",
        )

    @fastapi_app.api_route("/sitemap.xml", methods=["GET", "HEAD"], response_model=None)
    async def web_sitemap() -> Response:
        return _serve_web_file(
            WEB_DIR / "sitemap.xml",
            "application/xml; charset=utf-8",
            cache_control="public, max-age=3600",
        )

    @fastapi_app.api_route(
        "/google2504a8c536d2b1ae.html", methods=["GET", "HEAD"], response_model=None
    )
    async def google_site_verification_file() -> Response:
        return _serve_web_file(
            WEB_DIR / "google2504a8c536d2b1ae.html",
            "text/html; charset=utf-8",
            cache_control="public, max-age=3600",
        )

    @fastapi_app.api_route("/health", methods=["GET", "HEAD"], response_model=HealthResponse)
    async def health() -> HealthResponse:
        settings = get_settings()
        return HealthResponse(
            status="ok",
            service=settings.service_name,
            version=settings.version,
            yt_dlp_version=getattr(yt_dlp.version, "__version__", "unknown"),
            ffmpeg_available=is_ffmpeg_available(),
        )

    @fastapi_app.get("/api/v1/platforms", response_model=PlatformsResponse)
    async def platforms() -> PlatformsResponse:
        return PlatformsResponse(
            featured=FEATURED_PLATFORMS,
            total_supported_note="1000+ сайтов через yt-dlp",
        )

    @fastapi_app.get("/api/v1/quota", response_model=QuotaResponse)
    async def quota(request: Request) -> QuotaResponse:
        settings = get_settings()
        limit_day, remaining_day, reset_sec = get_daily_download_quota(request)
        return QuotaResponse(
            rate_limit_enabled=settings.rate_limit_enabled,
            downloads_limit_per_day=limit_day,
            downloads_remaining_today=remaining_day,
            downloads_reset_seconds=reset_sec,
            downloads_limit_per_min=settings.rate_limit_download_per_min,
            extracts_limit_per_min=settings.rate_limit_extract_per_min,
        )

    @fastapi_app.post(
        "/api/v1/extract",
        response_model=ExtractResponse,
        dependencies=[Depends(enforce_extract_rate_limit)],
    )
    async def extract_video(payload: ExtractRequest) -> ExtractResponse:
        safe_url = await validate_safe_url(payload.url)
        safe_url = await resolve_safe_redirects(safe_url)
        return await extract_info(safe_url)

    @fastapi_app.post(
        "/api/v1/download",
        dependencies=[Depends(enforce_download_rate_limit)],
    )
    async def download_post(payload: DownloadRequest) -> StreamingResponse:
        return await _handle_download(payload.url, payload.format_id)

    @fastapi_app.get(
        "/api/v1/download",
        dependencies=[Depends(enforce_download_rate_limit)],
    )
    async def download_get(
        url: str = Query(..., min_length=1, max_length=4096),
        format_id: str = Query(default="best", min_length=1, max_length=64),
    ) -> StreamingResponse:
        return await _handle_download(url, format_id)

    @fastapi_app.post(
        "/api/v1/jobs",
        response_model=JobStatusResponse,
        dependencies=[Depends(enforce_download_rate_limit)],
    )
    async def create_download_job(
        payload: DownloadRequest, request: Request
    ) -> JobStatusResponse:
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

        record = job_manager.create_job(
            safe_url,
            payload.format_id,
            settings,
            owner_ip=get_client_ip(request),
        )
        return record.to_response()

    @fastapi_app.get("/api/v1/jobs/{job_id}", response_model=JobStatusResponse)
    async def get_download_job(
        job_id: str,
        request: Request,
        token: str | None = Query(default=None, max_length=128),
    ) -> JobStatusResponse | JSONResponse:
        status = job_manager.get_status(
            job_id,
            client_ip=get_client_ip(request),
            token=token,
        )
        if status is None:
            return JSONResponse(
                status_code=404,
                content=ErrorResponse(
                    detail="Задача загрузки не найдена.",
                    error_code="JOB_NOT_FOUND",
                ).model_dump(),
            )
        return status

    @fastapi_app.head("/api/v1/jobs/{job_id}/file", response_model=None)
    async def head_download_job_file(
        job_id: str,
        request: Request,
        token: str | None = Query(default=None, max_length=128),
    ) -> Response:
        state, media = job_manager.peek_file_for_head(
            job_id,
            client_ip=get_client_ip(request),
            token=token,
        )
        if state == "not_ready":
            return Response(status_code=409)
        if state == "not_found" or media is None:
            return Response(status_code=404)
        headers = _build_media_headers(
            filename=media.filename,
            title=media.title,
            platform=media.platform,
            ext=media.ext,
            content_length=media.filesize,
            stream_mode="server-job",
        )
        return StreamingResponse(
            iter(()),
            status_code=200,
            media_type=media.content_type,
            headers=headers,
        )

    @fastapi_app.get("/api/v1/jobs/{job_id}/file", response_model=None)
    async def download_job_file(
        job_id: str,
        request: Request,
        token: str | None = Query(default=None, max_length=128),
    ) -> StreamingResponse | JSONResponse:
        state, media = job_manager.acquire_file_for_streaming(
            job_id,
            client_ip=get_client_ip(request),
            token=token,
        )
        if state == "in_progress":
            return JSONResponse(
                status_code=409,
                content=ErrorResponse(
                    detail="Файл уже передаётся другому запросу.",
                    error_code="JOB_NOT_READY",
                ).model_dump(),
            )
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
            cleanup_fn=functools.partial(
                job_manager.finalize_streamed_job, job_id, media.temp_dir
            ),
            stream_mode="server-job",
        )

    @fastapi_app.delete("/api/v1/jobs/{job_id}", response_model=JobCancelResponse)
    async def cancel_download_job(
        job_id: str,
        request: Request,
        token: str | None = Query(default=None, max_length=128),
    ) -> JobCancelResponse | JSONResponse:
        cancelled = job_manager.cancel_job(
            job_id,
            client_ip=get_client_ip(request),
            token=token,
        )
        if not cancelled:
            return JSONResponse(
                status_code=404,
                content=ErrorResponse(
                    detail="Задача загрузки не найдена.",
                    error_code="JOB_NOT_FOUND",
                ).model_dump(),
            )
        return JobCancelResponse(status="cancelled")

    return fastapi_app


app = create_app()
