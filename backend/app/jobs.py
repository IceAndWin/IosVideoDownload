"""Asynchronous background download job manager with live progress tracking."""

from __future__ import annotations

import asyncio
import hmac
import secrets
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

MAX_STORED_JOBS = 10

_TERMINAL_JOB_STATUSES = frozenset({"ready", "failed", "cancelled"})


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
    owner_ip: str | None = None
    access_token: str = field(default_factory=lambda: secrets.token_urlsafe(24))

    def to_response(self, *, include_token: bool = True) -> JobStatusResponse:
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
            download_token=self.access_token if include_token else None,
        )


class JobManager:
    """Thread-safe manager for background download jobs and TTL cleanup."""

    def __init__(self, max_stored_jobs: int = MAX_STORED_JOBS) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._lock = threading.Lock()
        self._max_stored_jobs = max(1, max_stored_jobs)

    @property
    def job_count(self) -> int:
        with self._lock:
            return len(self._jobs)

    def active_temp_dirs(self) -> set[Path]:
        """Return temp directories currently owned by live or streaming jobs."""
        dirs: set[Path] = set()
        with self._lock:
            for record in self._jobs.values():
                if record.media is not None:
                    dirs.add(record.media.temp_dir)
        return dirs

    def _select_eviction_candidate_locked(self) -> JobRecord | None:
        terminal_non_streaming = [
            r
            for r in self._jobs.values()
            if not r.streaming and r.status in _TERMINAL_JOB_STATUSES
        ]
        if not terminal_non_streaming:
            return None
        return min(
            terminal_non_streaming,
            key=lambda r: (
                0 if r.status in {"failed", "cancelled"} else 1,
                r.updated_at,
                r.created_at,
            ),
        )

    @staticmethod
    def _cleanup_evicted_records(records: list[JobRecord]) -> None:
        for record in records:
            record.cancel_event.set()
            task_running = record.task is not None and not record.task.done()
            if task_running:
                assert record.task is not None
                record.task.cancel()
            elif record.media is not None and not record.streaming:
                shutil.rmtree(record.media.temp_dir, ignore_errors=True)
                record.media = None

    def create_job(
        self,
        url: str,
        format_id: str,
        settings: Settings,
        *,
        owner_ip: str | None = None,
    ) -> JobRecord:
        record = JobRecord(
            job_id=uuid.uuid4().hex,
            url=url,
            format_id=format_id,
            owner_ip=owner_ip,
        )
        evicted: list[JobRecord] = []
        with self._lock:
            while len(self._jobs) >= self._max_stored_jobs:
                victim = self._select_eviction_candidate_locked()
                if victim is None:
                    raise MediaError(
                        "SERVER_BUSY",
                        "Сервер сейчас занят активными загрузками. Попробуйте через несколько секунд.",
                        status_code=503,
                    )
                self._jobs.pop(victim.job_id, None)
                victim.cancel_event.set()
                victim.status = "cancelled"
                victim.stage = "cancelled"
                evicted.append(victim)
            self._jobs[record.job_id] = record
        self._cleanup_evicted_records(evicted)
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

    @staticmethod
    def _is_authorized_locked(
        record: JobRecord,
        *,
        client_ip: str | None = None,
        token: str | None = None,
    ) -> bool:
        if record.owner_ip is None:
            return True
        if token and hmac.compare_digest(record.access_token, token):
            return True
        if client_ip is not None and record.owner_ip == client_ip:
            return True
        return False

    def get_status(
        self,
        job_id: str,
        *,
        client_ip: str | None = None,
        token: str | None = None,
    ) -> JobStatusResponse | None:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                return None
            if not self._is_authorized_locked(record, client_ip=client_ip, token=token):
                return None
            return record.to_response()

    def peek_file_for_head(
        self,
        job_id: str,
        *,
        client_ip: str | None = None,
        token: str | None = None,
    ) -> tuple[str, DownloadedMedia | None]:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                return "not_found", None
            if not self._is_authorized_locked(record, client_ip=client_ip, token=token):
                return "not_found", None
            if record.status != "ready" or record.media is None:
                return "not_ready", None
            if not record.media.file_path.exists():
                return "not_found", None
            return "ok", record.media

    def acquire_file_for_streaming(
        self,
        job_id: str,
        *,
        client_ip: str | None = None,
        token: str | None = None,
    ) -> tuple[str, DownloadedMedia | None]:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                return "not_found", None
            if not self._is_authorized_locked(record, client_ip=client_ip, token=token):
                return "not_found", None
            if record.streaming:
                return "in_progress", None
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

    def cancel_job(
        self,
        job_id: str,
        *,
        client_ip: str | None = None,
        token: str | None = None,
    ) -> bool:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                return False
            if not self._is_authorized_locked(record, client_ip=client_ip, token=token):
                return False
            self._jobs.pop(job_id, None)
            record.status = "cancelled"
            record.stage = "cancelled"
            record.cancel_event.set()
            task = record.task
            task_running = task is not None and not task.done()
            is_streaming = record.streaming
            media_ref = None if (task_running or is_streaming) else record.media
            if media_ref is not None:
                record.media = None

        if task_running and task is not None:
            task.cancel()
        elif media_ref is not None:
            shutil.rmtree(media_ref.temp_dir, ignore_errors=True)
        return True

    def cleanup_expired_jobs(self, ttl_seconds: int) -> int:
        now = time.time()
        expired: list[JobRecord] = []
        with self._lock:
            for job_id, record in list(self._jobs.items()):
                if record.streaming:
                    continue
                effective_ttl = (
                    min(ttl_seconds, 300) if record.status == "ready" else ttl_seconds
                )
                if (now - record.updated_at) >= effective_ttl:
                    expired.append(self._jobs.pop(job_id))

        self._cleanup_evicted_records(expired)
        return len(expired)

    def clear_all(self) -> None:
        with self._lock:
            records = list(self._jobs.values())
            self._jobs.clear()
        self._cleanup_evicted_records(records)


job_manager = JobManager()
