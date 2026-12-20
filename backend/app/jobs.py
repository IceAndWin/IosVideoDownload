"""Asynchronous background download job manager with live progress tracking."""

from __future__ import annotations

import asyncio
import shutil
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from app.config import Settings
from app.downloader import (
    DownloadCancelledError,
    DownloadedMedia,
    MediaError,
    download_media,
)
from app.schemas import ErrorCode, JobMode, JobStage, JobStatus, JobStatusResponse


@dataclass
class JobRecord:
    """In-memory state for a background server download/muxing job."""

    job_id: str
    url: str
    format_id: str
    mode: JobMode = "server_job"
    status: JobStatus = "downloading"
    stage: JobStage = "downloading"
    percent: float = 0.0
    speed_bps: int | None = None
    eta_seconds: int | None = None
    detail: str | None = None
    error_code: ErrorCode | None = None
    media: DownloadedMedia | None = None
    task: asyncio.Task[None] | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    streaming: bool = False

    def to_response(self) -> JobStatusResponse:
        return JobStatusResponse(
            job_id=self.job_id,
            mode=self.mode,
            status=self.status,
            stage=self.stage,
            percent=self.percent,
            speed_bps=self.speed_bps,
            eta_seconds=self.eta_seconds,
            detail=self.detail,
            error_code=self.error_code,
        )


class JobManager:
    """Thread-safe manager for background download jobs and TTL cleanup."""

    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._lock = threading.Lock()

    def create_job(self, url: str, format_id: str, settings: Settings) -> JobRecord:
        record = JobRecord(
            job_id=uuid.uuid4().hex,
            url=url,
            format_id=format_id,
        )
        with self._lock:
            self._jobs[record.job_id] = record
        record.task = asyncio.create_task(self._run_job(record, settings))
        return record

    async def _run_job(self, record: JobRecord, settings: Settings) -> None:
        def _on_progress(
            stage: str,
            percent: float,
            speed_bps: int | None,
            eta_seconds: int | None,
        ) -> None:
            with self._lock:
                if record.cancel_event.is_set() or record.status == "cancelled":
                    return
                normalized_stage: JobStage = "merging" if stage == "merging" else "downloading"
                record.stage = normalized_stage
                record.status = normalized_stage
                record.percent = percent
                record.speed_bps = speed_bps
                record.eta_seconds = eta_seconds
                record.updated_at = time.time()

        try:
            media = await download_media(
                record.url,
                format_id=record.format_id,
                settings=settings,
                progress_callback=_on_progress,
                cancel_event=record.cancel_event,
            )
        except (asyncio.CancelledError, DownloadCancelledError):
            with self._lock:
                media_ref = record.media
                record.media = None
                if record.job_id in self._jobs:
                    record.status = "cancelled"
                    record.stage = "cancelled"
                    record.speed_bps = None
                    record.eta_seconds = None
                    record.updated_at = time.time()
            if media_ref is not None:
                shutil.rmtree(media_ref.temp_dir, ignore_errors=True)
            return
        except MediaError as exc:
            with self._lock:
                if not record.cancel_event.is_set() and record.job_id in self._jobs:
                    record.status = "failed"
                    record.stage = "failed"
                    record.error_code = exc.error_code  # type: ignore[assignment]
                    record.detail = exc.detail
                    record.speed_bps = None
                    record.eta_seconds = None
                    record.updated_at = time.time()
            return
        except Exception:
            with self._lock:
                if not record.cancel_event.is_set() and record.job_id in self._jobs:
                    record.status = "failed"
                    record.stage = "failed"
                    record.error_code = "DOWNLOAD_FAILED"
                    record.detail = (
                        "Не удалось скачать видео. Попробуйте другое качество или повторите позже."
                    )
                    record.speed_bps = None
                    record.eta_seconds = None
                    record.updated_at = time.time()
            return

        cleanup_dir: Path | None = None
        with self._lock:
            if (
                record.cancel_event.is_set()
                or record.job_id not in self._jobs
                or record.status == "cancelled"
            ):
                cleanup_dir = media.temp_dir
            else:
                record.media = media
                record.status = "ready"
                record.stage = "ready"
                record.percent = 100.0
                record.speed_bps = None
                record.eta_seconds = None
                record.updated_at = time.time()

        if cleanup_dir is not None:
            shutil.rmtree(cleanup_dir, ignore_errors=True)

    def get_status(self, job_id: str) -> JobStatusResponse | None:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                return None
            return record.to_response()

    def acquire_file_for_streaming(self, job_id: str) -> tuple[str, DownloadedMedia | None]:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                return "not_found", None
            if record.status != "ready" or record.media is None:
                return "not_ready", None
            if not record.media.file_path.exists():
                return "not_found", None
            record.streaming = True
            return "ok", record.media

    def finalize_streamed_job(self, job_id: str, temp_dir: Path) -> None:
        shutil.rmtree(temp_dir, ignore_errors=True)
        with self._lock:
            self._jobs.pop(job_id, None)

    def cancel_job(self, job_id: str) -> bool:
        with self._lock:
            record = self._jobs.pop(job_id, None)
            if record is None:
                return False
            record.status = "cancelled"
            record.stage = "cancelled"
            record.cancel_event.set()
            media_ref = record.media
            record.media = None
            task = record.task

        if task is not None and not task.done():
            task.cancel()
        if media_ref is not None:
            shutil.rmtree(media_ref.temp_dir, ignore_errors=True)
        return True

    def cleanup_expired_jobs(self, ttl_seconds: int) -> int:
        now = time.time()
        expired: list[JobRecord] = []
        with self._lock:
            for job_id, record in list(self._jobs.items()):
                if record.streaming:
                    continue
                if (now - record.updated_at) >= ttl_seconds:
                    expired.append(self._jobs.pop(job_id))

        for record in expired:
            record.cancel_event.set()
            if record.task is not None and not record.task.done():
                record.task.cancel()
            if record.media is not None:
                shutil.rmtree(record.media.temp_dir, ignore_errors=True)
        return len(expired)

    def clear_all(self) -> None:
        with self._lock:
            records = list(self._jobs.values())
            self._jobs.clear()
        for record in records:
            record.cancel_event.set()
            if record.task is not None and not record.task.done():
                record.task.cancel()
            if record.media is not None:
                shutil.rmtree(record.media.temp_dir, ignore_errors=True)


job_manager = JobManager()
