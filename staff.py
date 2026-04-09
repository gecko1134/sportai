"""
Staff router — staff directory, role management, access control.

Endpoints:
  GET    /api/staff/         → list staff users (admin)
  POST   /api/staff/         → create staff user (admin)
  GET    /api/staff/me       → own staff profile (staff+)
  GET    /api/staff/{id}     → single staff user (admin)
  PATCH  /api/staff/{id}     → update role/status (admin)
  DELETE /api/staff/{id}     → deactivate (admin)
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
import uuid

from core.database import get_db
from core.auth import require_role, get_current_user, get_password_hash
from models.user import User, UserRole

router = APIRouter()

STAFF_ROLES = {UserRole.STAFF, UserRole.ADMIN, UserRole.INVESTOR}


# ── Schemas ───────────────────────────────────────────────────────────────────

class StaffCreate(BaseModel):
    email:        str        = Field(..., max_length=255)
    display_name: str        = Field(..., min_length=1, max_length=255)
    password:     str        = Field(..., min_length=8)
    role:         UserRole   = UserRole.STAFF
    department:   Optional[str] = None


class StaffUpdate(BaseModel):
    display_name: Optional[str]     = None
    role:         Optional[UserRole] = None
    is_active:    Optional[bool]    = None
    department:   Optional[str]     = None


class StaffResponse(BaseModel):
    id:           str
    email:        str
    display_name: str
    role:         UserRole
    is_active:    bool
    department:   Optional[str]
    created_at:   datetime

    model_config = {"from_attributes": True}


# ── Helper ────────────────────────────────────────────────────────────────────

def _to_response(u: User) -> StaffResponse:
    return StaffResponse(
        id=u.id,
        email=u.email,
        display_name=u.display_name,
        role=u.role,
        is_active=u.is_active,
        department=getattr(u, "department", None),
        created_at=u.created_at,
    )


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/me", response_model=StaffResponse)
async def my_staff_profile(
    current_user: User = Depends(require_role(UserRole.STAFF)),
):
    return _to_response(current_user)


@router.get("/", response_model=list[StaffResponse])
async def list_staff(
    role:      Optional[UserRole] = Query(None),
    is_active: Optional[bool]     = Query(True),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """List staff and admin users."""
    query = select(User).where(User.role.in_([r.value for r in STAFF_ROLES]))
    if is_active is not None:
        query = query.where(User.is_active == is_active)
    if role:
        query = query.where(User.role == role)
    query = query.order_by(User.display_name)
    result = await db.execute(query)
    return [_to_response(u) for u in result.scalars().all()]


@router.post("/", response_model=StaffResponse, status_code=status.HTTP_201_CREATED)
async def create_staff(
    req: StaffCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Create a staff or admin user account."""
    existing = await db.execute(select(User).where(User.email == req.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already in use")

    user = User(
        id=str(uuid.uuid4()),
        email=req.email,
        display_name=req.display_name,
        hashed_password=get_password_hash(req.password),
        role=req.role,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    return _to_response(user)


@router.get("/{user_id}", response_model=StaffResponse)
async def get_staff(
    user_id: str,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user or user.role not in STAFF_ROLES:
        raise HTTPException(status_code=404, detail="Staff user not found")
    return _to_response(user)


@router.patch("/{user_id}", response_model=StaffResponse)
async def update_staff(
    user_id: str,
    req: StaffUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user or user.role not in STAFF_ROLES:
        raise HTTPException(status_code=404, detail="Staff user not found")
    for field, value in req.model_dump(exclude_none=True).items():
        setattr(user, field, value)
    await db.flush()
    return _to_response(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_staff(
    user_id: str,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=422, detail="Cannot deactivate your own account")
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    await db.flush()
