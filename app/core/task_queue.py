import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
from typing import Any
from uuid import uuid4

from app.core.database import SessionFactory
from app.repositories.planting import PlantingRepository

logger = logging.getLogger(__name__)


class DuplicateJobError(Exception):
    def __init__(self, existing_job_id: str) -> None:
        self.existing_job_id = existing_job_id
        super().__init__(f"Job with this idempotency key already exists: {existing_job_id}")


@dataclass
class JobRecord:
    job_id: str
    owner_id: int
    job_type: str
    idempotency_key: str | None = None
    status: str = "queued"
    attempts: int = 0
    max_retries: int = 2
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: dict[str, Any] | None = None
    error: str | None = None


class BackgroundTaskQueue:
    def __init__(self) -> None:
        self._queue: asyncio.Queue[tuple[str, bool]] = asyncio.Queue()
        self._jobs: dict[str, JobRecord] = {}
        self._idempotency_index: dict[tuple[int, str], str] = {}
        self._worker_task: asyncio.Task | None = None

    async def enqueue_planting_export(
        self,
        owner_id: int,
        is_admin: bool = False,
        idempotency_key: str | None = None,
        simulate_fail: bool = False,
    ) -> tuple[JobRecord, bool]:
        if idempotency_key:
            idem_key = (owner_id, idempotency_key)
            existing_id = self._idempotency_index.get(idem_key)
            if existing_id and existing_id in self._jobs:
                return self._jobs[existing_id], False

        job_id = uuid4().hex[:12]
        record = JobRecord(
            job_id=job_id,
            owner_id=owner_id,
            job_type="plantings_summary_export",
            idempotency_key=idempotency_key,
            status="queued",
        )
        self._jobs[job_id] = record
        if idempotency_key:
            self._idempotency_index[(owner_id, idempotency_key)] = job_id

        await self._queue.put((job_id, is_admin, simulate_fail))
        return record, True

    def get_job(self, job_id: str) -> JobRecord | None:
        return self._jobs.get(job_id)

    async def run_job_by_id(self, job_id: str, is_admin: bool = False, simulate_fail: bool = False) -> JobRecord:
        record = self._jobs.get(job_id)
        if record is None:
            raise KeyError(f"Job {job_id} not found")

        if record.status == "completed" and record.result is not None:
            return record

        record.status = "running"
        record.started_at = datetime.now(timezone.utc)

        for attempt in range(record.max_retries + 1):
            record.attempts = attempt + 1
            try:
                if simulate_fail:
                    raise RuntimeError("Некоректні вхідні параметри або симульований збій задачі")

                await asyncio.sleep(0.2)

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
                record.error = None
                record.status = "completed"
                record.finished_at = datetime.now(timezone.utc)
                return record
            except Exception as exc:
                logger.warning(
                    "Спроба %d/%d для задачі %s завершилась помилкою: %s",
                    record.attempts,
                    record.max_retries + 1,
                    job_id,
                    exc,
                )
                if attempt < record.max_retries:
                    backoff_seconds = 0.2 * (2 ** attempt)
                    await asyncio.sleep(backoff_seconds)
                else:
                    record.error = str(exc)
                    record.status = "failed"
                    record.finished_at = datetime.now(timezone.utc)
                    return record

        return record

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
            job_id, is_admin, simulate_fail = await self._queue.get()
            try:
                if job_id in self._jobs:
                    await self.run_job_by_id(job_id, is_admin=is_admin, simulate_fail=simulate_fail)
            finally:
                self._queue.task_done()


task_queue = BackgroundTaskQueue()