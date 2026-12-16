import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
from typing import Any
from uuid import uuid4

from app.core.database import SessionFactory
from app.repositories.planting import PlantingRepository

logger = logging.getLogger(__name__)


@dataclass
class JobRecord:
    job_id: str
    owner_id: int
    job_type: str
    status: str = "queued"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: dict[str, Any] | None = None
    error: str | None = None


class BackgroundTaskQueue:
    def __init__(self) -> None:
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._jobs: dict[str, JobRecord] = {}
        self._worker_task: asyncio.Task | None = None

    async def enqueue_planting_export(self, owner_id: int, is_admin: bool = False) -> JobRecord:
        job_id = uuid4().hex[:12]
        record = JobRecord(
            job_id=job_id,
            owner_id=owner_id,
            job_type="plantings_summary_export",
            status="queued",
        )
        self._jobs[job_id] = record
        await self._queue.put((job_id, is_admin))
        return record

    def get_job(self, job_id: str) -> JobRecord | None:
        return self._jobs.get(job_id)

    async def start_worker(self) -> None:
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(self._worker_loop())

    async def stop_worker(self) -> None:
        if self._worker_task and not self._worker_task.done():
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass

    async def _worker_loop(self) -> None:
        while True:
            job_id, is_admin = await self._queue.get()
            record = self._jobs.get(job_id)
            if record is None:
                self._queue.task_done()
                continue

            record.status = "processing"
            record.started_at = datetime.now(timezone.utc)
            try:
                await asyncio.sleep(0.3)

                async with SessionFactory() as session:
                    repo = PlantingRepository(session)
                    items = await repo.get_all(
                        user_id=record.owner_id,
                        limit=1000,
                        offset=0,
                        is_admin=is_admin,
                    )

                total_area = round(sum(i.area_hectares for i in items), 2)
                total_seed_kg = round(sum(i.seed_amount_kg for i in items), 2)
                by_status: dict[str, int] = {}
                for item in items:
                    by_status[item.status] = by_status.get(item.status, 0) + 1

                record.result = {
                    "sampled_records": len(items),
                    "total_area_hectares": total_area,
                    "total_seed_amount_kg": total_seed_kg,
                    "by_status": by_status,
                }
                record.status = "completed"
            except Exception as exc:
                logger.exception("Помилка фонової задачі %s", job_id)
                record.error = str(exc)
                record.status = "failed"
            finally:
                record.finished_at = datetime.now(timezone.utc)
                self._queue.task_done()


task_queue = BackgroundTaskQueue()