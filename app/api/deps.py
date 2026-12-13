from typing import Annotated, AsyncIterator
from fastapi import Depends, Header, HTTPException, Query

from app.repos.memory import cultivars_db
from app.repos.cultivar import CultivarRepo


async def get_repo() -> AsyncIterator[CultivarRepo]:
    repo = CultivarRepo(store=cultivars_db)
    try:
        yield repo
    finally:
        pass


RepoDep = Annotated[CultivarRepo, Depends(get_repo)]


async def get_current_user(x_token: str | None = Header(None, alias="X-Token")) -> str:
    if not x_token:
        raise HTTPException(status_code=401, detail="Заголовок X-Token відсутній")
    return f"user-{x_token}"


CurrentUser = Annotated[str, Depends(get_current_user)]


def pagination_params(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> dict[str, int]:
    """Спільні параметри пагінації."""
    return {"limit": limit, "offset": offset}


Pagination = Annotated[dict[str, int], Depends(pagination_params)]