"""
Members router — membership management, churn pipeline, tier operations.

Endpoints:
  GET    /api/members/          → paginated member list (staff+)
  POST   /api/members/          → enroll new member (staff+)
  GET    /api/members/me        → own profile (member+)
  GET    /api/members/stats     → tier breakdown + MRR (staff+)
  GET    /api/members/at-risk   → churn_score >= threshold (staff+)
  GET    /api/members/{id}      → single member (staff+)
  PATCH  /api/members/{id}      → update member (staff+)
  DELETE /api/members/{id}      → deactivate (admin)
  POST   /api/members/{id}/upgrade  → tier upgrade (staff+)
  GET    /api/members/{id}/bookings → booking history (staff+)
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from pydantic import BaseModel, Field
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
import uuid

from core.database import get_db
from core.auth import require_role, get_current_user
from models.user import User, UserRole
from models.domain import Member, MembershipTier, MEMBERSHIP_RATES, Booking

router = APIRouter()


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class MemberCreate(BaseModel):
    user_id:       str
    first_name:    str            = Field(..., min_length=1, max_length=100)
    last_name:     str            = Field(..., min_length=1, max_length=100)
    email:         str            = Field(..., max_length=255)
    phone:         Optional[str]  = Field(None, max_length=20)
    tier:          MembershipTier = MembershipTier.COMMUNITY
    join_date:     date
    health_consent: bool          = False


class MemberUpdate(BaseModel):
    first_name:     Optional[str]            = None
    last_name:      Optional[str]            = None
    phone:          Optional[str]            = None
    tier:           Optional[MembershipTier] = None
    is_active:      Optional[bool]           = None
    health_consent: Optional[bool]           = None


class MemberResponse(BaseModel):
    id:             str
    first_name:     str
    last_name:      str
    email:          str
    phone:          Optional[str]
    tier:           MembershipTier
    monthly_rate:   int
    join_date:      date
    last_visit:     Optional[datetime]
    is_active:      bool
    churn_score:    Optional[float]
    lifetime_value: float

    model_config = {"from_attributes": True}


class MemberStats(BaseModel):
    total_members:             int
    active_members:            int
    tier_breakdown:            dict
    avg_lifetime_value:        float
    avg_churn_score:           Optional[float]
    monthly_recurring_revenue: float
    at_risk_count:             int


class TierUpgradeRequest(BaseModel):
    new_tier: MembershipTier
    reason:   Optional[str] = None


# ── Helper ────────────────────────────────────────────────────────────────────

def _to_response(m: Member) -> MemberResponse:
    return MemberResponse(
        id=m.id,
        first_name=m.first_name,
        last_name=m.last_name,
        email=m.email,
        phone=m.phone,
        tier=m.tier,
        monthly_rate=MEMBERSHIP_RATES[m.tier],
        join_date=m.join_date,
        last_visit=m.last_visit,
        is_active=m.is_active,
        churn_score=float(m.churn_score) if m.churn_score is not None else None,
        lifetime_value=float(m.lifetime_value or 0),
    )


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/stats", response_model=MemberStats)
async def member_stats(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Tier breakdown, MRR, at-risk count. Primary dashboard KPI feed."""
    result = await db.execute(select(Member))
    all_members = result.scalars().all()
    active = [m for m in all_members if m.is_active]

    tier_breakdown = {tier.value: 0 for tier in MembershipTier}
    for m in active:
        tier_breakdown[m.tier.value] += 1

    mrr = sum(MEMBERSHIP_RATES[m.tier] for m in active)
    avg_ltv = sum(float(m.lifetime_value or 0) for m in active) / len(active) if active else 0.0
    churn_scores = [float(m.churn_score) for m in active if m.churn_score is not None]
    avg_churn = sum(churn_scores) / len(churn_scores) if churn_scores else None
    at_risk = sum(1 for m in active if m.churn_score and float(m.churn_score) >= 0.65)

    return MemberStats(
        total_members=len(all_members),
        active_members=len(active),
        tier_breakdown=tier_breakdown,
        avg_lifetime_value=round(avg_ltv, 2),
        avg_churn_score=round(avg_churn, 3) if avg_churn else None,
        monthly_recurring_revenue=float(mrr),
        at_risk_count=at_risk,
    )


@router.get("/at-risk", response_model=list[MemberResponse])
async def at_risk_members(
    threshold: float = Query(0.65, ge=0.0, le=1.0),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Members at churn risk >= threshold. Feeds AI retention workflow."""
    result = await db.execute(
        select(Member).where(
            and_(Member.is_active == True, Member.churn_score >= threshold)
        ).order_by(Member.churn_score.desc())
    )
    return [_to_response(m) for m in result.scalars().all()]


@router.get("/me", response_model=MemberResponse)
async def my_profile(
    current_user: User = Depends(require_role(UserRole.MEMBER)),
    db: AsyncSession = Depends(get_db),
):
    """Authenticated member's own profile."""
    result = await db.execute(select(Member).where(Member.user_id == current_user.id))
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member profile not found")
    return _to_response(member)


@router.get("/", response_model=list[MemberResponse])
async def list_members(
    tier:      Optional[MembershipTier] = Query(None),
    is_active: Optional[bool]           = Query(None),
    skip:      int                      = Query(0, ge=0),
    limit:     int                      = Query(100, ge=1, le=500),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Paginated member list with optional tier/status filter."""
    query = select(Member)
    filters = []
    if tier is not None:
        filters.append(Member.tier == tier)
    if is_active is not None:
        filters.append(Member.is_active == is_active)
    if filters:
        query = query.where(and_(*filters))
    query = query.order_by(Member.last_name, Member.first_name).offset(skip).limit(limit)
    result = await db.execute(query)
    return [_to_response(m) for m in result.scalars().all()]


@router.post("/", response_model=MemberResponse, status_code=status.HTTP_201_CREATED)
async def create_member(
    req: MemberCreate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Enroll a new member. Validates no duplicate email."""
    existing = await db.execute(select(Member).where(Member.email == req.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="A member with this email already exists")

    member = Member(
        id=str(uuid.uuid4()),
        user_id=req.user_id,
        first_name=req.first_name,
        last_name=req.last_name,
        email=req.email,
        phone=req.phone,
        tier=req.tier,
        join_date=req.join_date,
        health_consent=req.health_consent,
        is_active=True,
        lifetime_value=Decimal("0.00"),
    )
    db.add(member)
    await db.flush()
    return _to_response(member)


@router.get("/{member_id}", response_model=MemberResponse)
async def get_member(
    member_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    member = await db.get(Member, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    return _to_response(member)


@router.patch("/{member_id}", response_model=MemberResponse)
async def update_member(
    member_id: str,
    req: MemberUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    member = await db.get(Member, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    for field, value in req.model_dump(exclude_none=True).items():
        setattr(member, field, value)
    await db.flush()
    return _to_response(member)


@router.post("/{member_id}/upgrade", response_model=MemberResponse)
async def upgrade_tier(
    member_id: str,
    req: TierUpgradeRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Tier upgrade/downgrade. Accrues prorated delta into lifetime_value."""
    member = await db.get(Member, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    old_rate = MEMBERSHIP_RATES[member.tier]
    new_rate = MEMBERSHIP_RATES[req.new_tier]
    member.tier = req.new_tier
    if new_rate > old_rate:
        member.lifetime_value = (member.lifetime_value or Decimal("0")) + Decimal(str(new_rate - old_rate))
    await db.flush()
    return _to_response(member)


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_member(
    member_id: str,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Soft-delete: is_active=False. Preserves all booking history."""
    member = await db.get(Member, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    member.is_active = False
    await db.flush()


@router.get("/{member_id}/bookings")
async def member_booking_history(
    member_id: str,
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Full booking history for a member. Used for LTV and churn analysis."""
    if not await db.get(Member, member_id):
        raise HTTPException(status_code=404, detail="Member not found")
    result = await db.execute(
        select(Booking)
        .where(Booking.member_id == member_id)
        .order_by(Booking.booking_date.desc())
        .limit(limit)
    )
    return [
        {
            "id": b.id,
            "facility_id": b.facility_id,
            "sport_type": b.sport_type,
            "booking_date": b.booking_date.isoformat(),
            "start_time": str(b.start_time),
            "duration_mins": b.duration_mins,
            "status": b.status.value,
            "final_price": float(b.final_price),
        }
        for b in result.scalars().all()
    ]
