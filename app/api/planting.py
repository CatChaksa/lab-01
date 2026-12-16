import logging
from time import perf_counter
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth_deps import CurrentUser, get_current_user
from app.api.deps_db import get_session
from app.api.openapi_ids import make_operation_id
from app.errors import NotFound, PlantingClosed, Problem, ValidationError
from app.repositories.planting import PlantingRepository
from app.core.task_queue import task_queue
from app.schemas.planting import (
    PlantingCreate,
    PlantingCursorPage,
    PlantingJobResponse,
    PlantingPublic,
    PlantingUpdate,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/plantings",
    tags=["plantings"],
    dependencies=[Depends(get_current_user)],
    generate_unique_id_function=make_operation_id,
)

LimitQuery = Annotated[
    int,
    Query(
        ge=1,
        le=100,
        description="Кількість записів на сторінці (від 1 до 100, за замовчуванням 20).",
    ),
]
OffsetQuery = Annotated[
    int,
    Query(
        ge=0,
        description="Зміщення від початку списку (не менше 0, за замовчуванням 0).",
    ),
]
CursorQuery = Annotated[
    str | None,
    Query(
        min_length=1,
        max_length=256,
        description="Base64-курсор за складеним ключем (planting_date, id) після попередньої сторінки.",
    ),
]

ERROR_RESPONSES: dict[int | str, dict] = {
    401: {"model": Problem, "description": "Невалідний або відсутній Bearer-токен."},
    404: {
        "model": Problem,
        "description": "Висадку не знайдено або вона належить іншому користувачу.",
    },
    409: {
        "model": Problem,
        "description": "Конфлікт стану: висадку вже завершено або скасовано.",
    },
    422: {
        "model": Problem,
        "description": "Помилка валідації вхідних даних або порожнє тіло запиту.",
    },
}


@router.get(
    "",
    response_model=list[PlantingPublic],
    summary="Список висадок користувача (offset-пагінація)",
    description=(
        "Повертає сторінку висадок поточного авторизованого користувача з пагінацією "
        "`limit` та `offset`. Чужі записи не повертаються. Адміністратор бачить усі висадки."
    ),
    responses={
        401: ERROR_RESPONSES[401],
        422: ERROR_RESPONSES[422],
    },
)
async def list_plantings(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: CurrentUser,
    limit: LimitQuery = 20,
    offset: OffsetQuery = 0,
) -> list[PlantingPublic]:
    is_admin = current_user.role == "admin"
    repo = PlantingRepository(session)

    t_db0 = perf_counter()
    raw_items = list(await repo.get_all(current_user.id, limit, offset, is_admin=is_admin))
    db_ms = (perf_counter() - t_db0) * 1000

    t_ser0 = perf_counter()
    items = [PlantingPublic.model_validate(i) for i in raw_items]
    ser_ms = (perf_counter() - t_ser0) * 1000

    logger.info("profile path=%s db=%.1f ser=%.1f n=%d", request.url.path, db_ms, ser_ms, len(items))
    return items

@router.post(
    "/export-job",
    response_model=PlantingJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Поставити задачу формування звіту по висадках у чергу",
    description=(
        "Додає задачу формування зведеного звіту по висадках у фонову чергу "
        "та одразу повертає `202 Accepted`, заголовок `Location` і `job_id`. "
        "Підтримує заголовок `Idempotency-Key` для уникнення дублювання задач."
    ),
    responses={
        401: ERROR_RESPONSES[401],
    },
)
async def enqueue_planting_export(
    current_user: CurrentUser,
    response: Response,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> PlantingJobResponse:
    is_admin = current_user.role == "admin"
    job, _ = await task_queue.enqueue_planting_export(
        owner_id=current_user.id,
        is_admin=is_admin,
        idempotency_key=idempotency_key,
    )
    response.headers["Location"] = f"/api/v1/plantings/jobs/{job.job_id}"
    return PlantingJobResponse(**job.__dict__)


@router.get(
    "/jobs/{job_id}",
    response_model=PlantingJobResponse,
    summary="Перевірити статус фонової задачі",
    description="Повертає поточний статус (`queued`, `processing`, `completed`, `failed`) та результат задачі.",
    responses={
        401: ERROR_RESPONSES[401],
        404: ERROR_RESPONSES[404],
    },
)
async def get_planting_job_status(
    job_id: str,
    current_user: CurrentUser,
) -> PlantingJobResponse:
    job = task_queue.get_job(job_id)
    if not job or (current_user.role != "admin" and job.owner_id != current_user.id):
        raise NotFound(detail="Задачу не знайдено")
    return PlantingJobResponse(**job.__dict__)

@router.get(
    "/cursor",
    response_model=PlantingCursorPage,
    summary="Список висадок користувача (cursor-based пагінація)",
    description=(
        "Повертає сторінку висадок за складеним ключем `(planting_date, id)` у base64-курсорі "
        "разом із `next_cursor` та `has_more`."
    ),
    responses={
        401: ERROR_RESPONSES[401],
        422: ERROR_RESPONSES[422],
    },
)
async def list_plantings_cursor(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: CurrentUser,
    limit: LimitQuery = 20,
    after_cursor: CursorQuery = None,
) -> PlantingCursorPage:
    is_admin = current_user.role == "admin"
    repo = PlantingRepository(session)

    t_db0 = perf_counter()
    raw_items, next_cursor, has_more = await repo.get_cursor_page(
        current_user.id,
        limit=limit,
        after_cursor=after_cursor,
        is_admin=is_admin,
    )
    raw_list = list(raw_items)
    db_ms = (perf_counter() - t_db0) * 1000

    t_ser0 = perf_counter()
    items = [PlantingPublic.model_validate(i) for i in raw_list]
    ser_ms = (perf_counter() - t_ser0) * 1000

    logger.info("profile path=%s db=%.1f ser=%.1f n=%d", request.url.path, db_ms, ser_ms, len(items))
    return PlantingCursorPage(
        items=items,
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.get(
    "/{planting_id}",
    response_model=PlantingPublic,
    summary="Отримати висадку за ID",
    description=(
        "Повертає картку висадки за ідентифікатором, якщо вона належить поточному користувачу. "
        "Для неіснуючих та чужих висадок повертає `404` (адмін бачить усі)."
    ),
    responses={
        401: ERROR_RESPONSES[401],
        404: ERROR_RESPONSES[404],
        422: ERROR_RESPONSES[422],
    },
)
async def get_planting(
    planting_id: int,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PlantingPublic:
    is_admin = current_user.role == "admin"
    repo = PlantingRepository(session)
    planting = await repo.get_by_id(planting_id, current_user.id, is_admin=is_admin)
    if not planting:
        raise NotFound(detail="Висадку не знайдено")
    return PlantingPublic.model_validate(planting)


@router.post(
    "",
    response_model=PlantingPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Створити висадку",
    description=(
        "Створює нову висадку для поточного користувача. "
        "За замовчуванням висадка отримує статус `active`."
    ),
    responses={
        401: ERROR_RESPONSES[401],
        422: ERROR_RESPONSES[422],
    },
)
async def create_planting(
    data: PlantingCreate,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PlantingPublic:
    repo = PlantingRepository(session)
    new_planting = await repo.create(data.model_dump(), owner_id=current_user.id)
    return PlantingPublic.model_validate(new_planting)


@router.patch(
    "/{planting_id}",
    response_model=PlantingPublic,
    summary="Оновити висадку",
    description=(
        "Частково оновлює поля висадки поточного користувача. "
        "Зміна заборонена для висадок у статусах `completed` та `cancelled` (`409`). "
        "Порожнє тіло запиту відхиляється (`422`). Адмін може оновлювати будь-яку висадку."
    ),
    responses=ERROR_RESPONSES,
)
async def update_planting(
    planting_id: int,
    data: PlantingUpdate,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PlantingPublic:
    is_admin = current_user.role == "admin"
    repo = PlantingRepository(session)

    existing = await repo.get_by_id(planting_id, current_user.id, is_admin=is_admin)
    if not existing:
        raise NotFound(detail="Висадку не знайдено")
    if existing.status in ("completed", "cancelled"):
        raise PlantingClosed(detail="Неможливо змінити завершену або скасовану висадку")

    fields = data.model_dump(exclude_unset=True)
    if not fields:
        raise ValidationError(detail="Порожнє тіло запиту")

    updated = await repo.update(planting_id, current_user.id, fields, is_admin=is_admin)
    return PlantingPublic.model_validate(updated)


@router.delete(
    "/{planting_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити висадку",
    description=(
        "Видаляє висадку поточного користувача за ID і повертає `204 No Content`. "
        "Якщо запис не знайдено або належить іншому користувачу — повертає `404`. "
        "Адмін може видаляти будь-яку висадку."
    ),
    responses={
        401: ERROR_RESPONSES[401],
        404: ERROR_RESPONSES[404],
        422: ERROR_RESPONSES[422],
    },
)
async def delete_planting(
    planting_id: int,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    is_admin = current_user.role == "admin"
    repo = PlantingRepository(session)
    deleted = await repo.delete(planting_id, current_user.id, is_admin=is_admin)
    if not deleted:
        raise NotFound(detail="Висадку не знайдено")
    return None

