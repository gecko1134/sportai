"""Auth router — login, token refresh, user management."""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from datetime import datetime, timezone

from core.database import get_db
from core.auth import verify_password, create_access_token, create_refresh_token, require_role, get_current_user
from core.config import settings
from models.user import User, UserRole

router = APIRouter()

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str

class UserCreate(BaseModel):
    email: str
    display_name: str
    password: str
    role: UserRole = UserRole.MEMBER

@router.post("/token", response_model=Token)
async def login(form: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == form.username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(form.password, user.hashed_pw):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    user.last_login = datetime.now(timezone.utc)
    return Token(
        access_token=create_access_token({"sub": user.id, "role": user.role.value}),
        refresh_token=create_refresh_token(user.id),
        role=user.role.value,
    )

@router.get("/me")
async def me(current_user: User = Depends(get_current_user)):
    return {"id": current_user.id, "email": current_user.email, "role": current_user.role.value, "display_name": current_user.display_name}
