"""
Auth core — JWT tokens with 6-tier role-based access control.

Roles (lowest → highest privilege):
  public     → unauthenticated, read-only public schedule
  member     → booking, personal profile, class registration
  sponsor    → sponsor portal, attribution reports, CLO data
  investor   → financial dashboards, DSCR, projections
  staff      → facility management, event ops, referee scheduling
  admin      → full platform access, user management, AI config

Replaces the flat secrets.json / viewer|analyst|admin model.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.config import settings
from core.database import get_db
from models.user import User, UserRole

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")

# Role hierarchy — higher index = more privilege
ROLE_LEVELS = {
    UserRole.PUBLIC:   0,
    UserRole.MEMBER:   1,
    UserRole.SPONSOR:  2,
    UserRole.INVESTOR: 3,
    UserRole.STAFF:    4,
    UserRole.ADMIN:    5,
}


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    return create_access_token(
        {"sub": user_id, "type": "refresh"},
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        if not user_id:
            raise credentials_exc
    except JWTError:
        raise credentials_exc

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise credentials_exc
    return user


def require_role(minimum_role: UserRole):
    """
    FastAPI dependency factory.
    Usage: user: User = Depends(require_role(UserRole.STAFF))
    """
    async def _require(user: User = Depends(get_current_user)) -> User:
        if ROLE_LEVELS[user.role] < ROLE_LEVELS[minimum_role]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires {minimum_role.value} access or higher.",
            )
        return user
    return _require


# Convenience shortcuts
require_member   = Depends(require_role(UserRole.MEMBER))
require_sponsor  = Depends(require_role(UserRole.SPONSOR))
require_investor = Depends(require_role(UserRole.INVESTOR))
require_staff    = Depends(require_role(UserRole.STAFF))
require_admin    = Depends(require_role(UserRole.ADMIN))
