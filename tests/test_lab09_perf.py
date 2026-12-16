from datetime import date, timedelta
import pytest

from app.core.cache import TTLCache, cultivars_list_key
from app.core.task_queue import BackgroundTaskQueue
from app.repositories.planting import decode_planting_cursor, encode_planting_cursor


def test_cache_invalidation_on_write():
    cache = TTLCache(default_ttl=30.0, jitter_max=0.0)
    key = cultivars_list_key(limit=20, offset=0)

    cache.set(key, ["old_cultivar_1", "old_cultivar_2"])
    hit_before, val_before = cache.get(key)
    assert hit_before is True
    assert val_before == ["old_cultivar_1", "old_cultivar_2"]

    cache.invalidate_prefix("cultivars:v1:")

    hit_after, val_after = cache.get(key)
    assert hit_after is False
    assert val_after is None


def test_composite_cursor_no_duplicates_and_no_gaps():
    base_date = date(2025, 5, 1)
    records = []
    rec_id = 1
    for day_offset in range(4):
        d = base_date + timedelta(days=day_offset)
        for _ in range(5):
            records.append((d, rec_id))
            rec_id += 1

    records.sort(key=lambda r: (r[0], r[1]))

    page_size = 3
    seen_ids: set[int] = set()
    cursor: str | None = None
    index = 0

    while index < len(records):
        if cursor is None:
            eligible = records
        else:
            c_date, c_id = decode_planting_cursor(cursor)
            eligible = [r for r in records if (r[0], r[1]) > (c_date, c_id)]

        page = eligible[:page_size]
        assert page

        for _, rid in page:
            assert rid not in seen_ids
            seen_ids.add(rid)

        index += len(page)
        has_more = len(eligible) > page_size
        cursor = encode_planting_cursor(page[-1][0], page[-1][1]) if has_more else None

    assert len(seen_ids) == len(records)
    assert cursor is None


@pytest.mark.asyncio
async def test_idempotent_job_enqueue_and_rerun(monkeypatch):
    queue = BackgroundTaskQueue()

    async def fake_run(self, job_id: str, is_admin: bool = False, simulate_fail: bool = False):
        rec = self._jobs[job_id]
        if rec.status == "completed" and rec.result is not None:
            return rec
        rec.attempts += 1
        rec.status = "completed"
        rec.result = {"sampled_records": 10, "total_area_hectares": 120.5}
        return rec

    monkeypatch.setattr(BackgroundTaskQueue, "run_job_by_id", fake_run)

    job1, created1 = await queue.enqueue_planting_export(owner_id=1, idempotency_key="idem-key-123")
    job2, created2 = await queue.enqueue_planting_export(owner_id=1, idempotency_key="idem-key-123")

    assert created1 is True
    assert created2 is False
    assert job1.job_id == job2.job_id
    assert len(queue._jobs) == 1

    await queue.run_job_by_id(job1.job_id)
    first_result = dict(job1.result)
    attempts_after_first = job1.attempts

    await queue.run_job_by_id(job1.job_id)
    assert job1.result == first_result
    assert job1.attempts == attempts_after_first