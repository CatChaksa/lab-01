from typing import Annotated
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
import jwt

from app.api.deps_db import get_session
from app.core.security import decode_token
from app.models.user import User
from app.errors import Unauthorized, Forbidden

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")

async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)]
) -> User:
    credentials_exception = Unauthorized(detail="Недійсні дані автентифікації")
    
    try:
        payload = decode_token(token)
        user_id: str = payload.get("sub")
        token_type: str = payload.get("typ")
        
        if token_type != "access":
            raise credentials_exception
        if user_id is None:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception

    user = await session.get(User, int(user_id))
    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise Forbidden(detail="Неактивний користувач")
    
    return user

CurrentUser = Annotated[User, Depends(get_current_user)]

def require_roles(*allowed_roles: str):
    async def role_checker(current_user: CurrentUser) -> User:
        if current_user.role not in allowed_roles:
            raise Forbidden(detail="Недостатньо прав для виконання цієї дії")
        return current_user

    return role_checker