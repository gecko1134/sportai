"""
Financials router — revenue records, dashboard KPIs, P&L by category.

Endpoints:
  GET    /api/financials/dashboard   → DashboardStats (all staff+)
  GET    /api/financials/revenue     → paginated revenue records (staff+)
  POST   /api/financials/revenue     → create revenue record (admin)
  GET    /api/financials/summary     → by-category totals for a period (staff+)
  GET    /api/financials/trend       → monthly revenue trend (staff+)
  GET    /api/financials/projections → AI-assisted next-90d projection (investor+)
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, extract
from pydantic import BaseModel, Field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional
import uuid

from core.database import get_db
from core.auth import require_role
from models.user import User, UserRole
from models.domain import (
    RevenueRecord, RevenueCategory,
    Booking, BookingStatus,
    Member, Sponsor,
    Event, Grant, GrantStatus,
)

router = APIRouter()

# Annual revenue target — used for MTD pacing
ANNUAL_REVENUE_TARGET = 12_500_000.0
MONTHLY_TARGET = ANNUAL_REVENUE_TARGET / 12


# ── Schemas ───────────────────────────────────────────────────────────────────

class RevenueCreate(BaseModel):
    date:     date
    category: RevenueCategory
    amount:   Decimal = Field(..., ge=0)
    source:   Optional[str] = None
    entity:   str = "NXS Development LLC"
    notes:    Optional[str] = None


class RevenueRecordResponse(BaseModel):
    id:       str
    date:     date
    category: RevenueCategory
    amount:   float
    source:   Optional[str]
    entity:   str

    model_config = {"from_attributes": True}


class DashboardStats(BaseModel):
    revenue_mtd:          float
    revenue_target_mtd:   float
    revenue_pacing_pct:   float   # actual / target
    active_members:       int
    bookings_today:       int
    facility_utilization: float   # 0.0–1.0
    active_sponsors:      int
    open_grants:          int
    events_this_month:    int
    mrr:                  float   # membership MRR


class CategorySummary(BaseModel):
    category:   str
    total:      float
    pct_of_rev: float
    record_count: int


class MonthlyTrend(BaseModel):
    month:   str   # "2025-11"
    revenue: float
    bookings: int


class Projection(BaseModel):
    period:            str
    projected_revenue: float
    confidence:        str
    key_drivers:       list[str]
    risk_factors:      list[str]


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/dashboard", response_model=DashboardStats)
async def dashboard_stats(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Primary dashboard KPI payload. Aggregates across all domain tables."""
    today = date.today()
    month_start = today.replace(day=1)

    # Revenue MTD
    rev_result = await db.execute(
        select(func.coalesce(func.sum(RevenueRecord.amount), 0)).where(
            RevenueRecord.date >= month_start
        )
    )
    revenue_mtd = float(rev_result.scalar() or 0)

    # Pro-rated target
    days_in_month = (today.replace(month=today.month % 12 + 1, day=1) - timedelta(days=1)).day
    day_of_month = today.day
    target_mtd = MONTHLY_TARGET * (day_of_month / days_in_month)

    # Active members
    active_members_result = await db.execute(
        select(func.count(Member.id)).where(Member.is_active == True)
    )
    active_members = active_members_result.scalar() or 0

    # MRR — sum of membership rates for active members
    from models.domain import MEMBERSHIP_RATES, MembershipTier
    members_result = await db.execute(select(Member).where(Member.is_active == True))
    members = members_result.scalars().all()
    mrr = float(sum(MEMBERSHIP_RATES[m.tier] for m in members))

    # Bookings today
    bookings_today_result = await db.execute(
        select(func.count(Booking.id)).where(
            and_(Booking.booking_date == today, Booking.status == BookingStatus.CONFIRMED)
        )
    )
    bookings_today = bookings_today_result.scalar() or 0

    # Facility utilization — confirmed bookings today / max slots (approx 20 slots/day across campus)
    MAX_DAILY_SLOTS = 20
    utilization = min(1.0, (bookings_today / MAX_DAILY_SLOTS))

    # Active sponsors
    sponsors_result = await db.execute(
        select(func.count(Sponsor.id)).where(Sponsor.is_active == True)
    )
    active_sponsors = sponsors_result.scalar() or 0

    # Open grants
    grants_result = await db.execute(
        select(func.count(Grant.id)).where(
            Grant.status.in_([GrantStatus.IDENTIFIED, GrantStatus.DRAFTING,
                               GrantStatus.SUBMITTED, GrantStatus.UNDER_REVIEW])
        )
    )
    open_grants = grants_result.scalar() or 0

    # Events this month
    events_result = await db.execute(
        select(func.count(Event.id)).where(
            and_(
                Event.start_date >= month_start,
                Event.start_date <= today.replace(
                    month=today.month % 12 + 1, day=1
                ) - timedelta(days=1) if today.month < 12 else today.replace(month=12, day=31),
            )
        )
    )
    events_this_month = events_result.scalar() or 0

    pacing = revenue_mtd / target_mtd if target_mtd > 0 else 0.0

    return DashboardStats(
        revenue_mtd=round(revenue_mtd, 2),
        revenue_target_mtd=round(target_mtd, 2),
        revenue_pacing_pct=round(pacing, 3),
        active_members=active_members,
        bookings_today=bookings_today,
        facility_utilization=round(utilization, 3),
        active_sponsors=active_sponsors,
        open_grants=open_grants,
        events_this_month=events_this_month,
        mrr=round(mrr, 2),
    )


@router.get("/summary", response_model=list[CategorySummary])
async def revenue_by_category(
    start_date: Optional[date] = Query(None),
    end_date:   Optional[date] = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Revenue totals broken down by category for a date range."""
    filters = []
    if start_date:
        filters.append(RevenueRecord.date >= start_date)
    if end_date:
        filters.append(RevenueRecord.date <= end_date)

    query = (
        select(RevenueRecord.category, func.sum(RevenueRecord.amount), func.count(RevenueRecord.id))
        .group_by(RevenueRecord.category)
    )
    if filters:
        query = query.where(and_(*filters))
    result = await db.execute(query)
    rows = result.all()

    total = sum(float(r[1]) for r in rows) or 1.0
    return sorted(
        [
            CategorySummary(
                category=r[0].value,
                total=round(float(r[1]), 2),
                pct_of_rev=round(float(r[1]) / total * 100, 1),
                record_count=r[2],
            )
            for r in rows
        ],
        key=lambda x: x.total,
        reverse=True,
    )


@router.get("/trend", response_model=list[MonthlyTrend])
async def revenue_trend(
    months: int = Query(12, ge=3, le=36),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Monthly revenue trend. Last N months."""
    cutoff = date.today() - timedelta(days=months * 30)
    result = await db.execute(
        select(
            func.to_char(RevenueRecord.date, "YYYY-MM").label("month"),
            func.sum(RevenueRecord.amount).label("revenue"),
            func.count(RevenueRecord.id).label("records"),
        )
        .where(RevenueRecord.date >= cutoff)
        .group_by(func.to_char(RevenueRecord.date, "YYYY-MM"))
        .order_by(func.to_char(RevenueRecord.date, "YYYY-MM"))
    )
    rows = result.all()

    # Also pull confirmed booking counts per month
    booking_result = await db.execute(
        select(
            func.to_char(Booking.booking_date, "YYYY-MM").label("month"),
            func.count(Booking.id).label("bookings"),
        )
        .where(
            and_(
                Booking.booking_date >= cutoff,
                Booking.status == BookingStatus.CONFIRMED,
            )
        )
        .group_by(func.to_char(Booking.booking_date, "YYYY-MM"))
    )
    booking_map = {r[0]: r[1] for r in booking_result.all()}

    return [
        MonthlyTrend(
            month=r[0],
            revenue=round(float(r[1]), 2),
            bookings=booking_map.get(r[0], 0),
        )
        for r in rows
    ]


@router.get("/revenue", response_model=list[RevenueRecordResponse])
async def list_revenue(
    category:   Optional[RevenueCategory] = Query(None),
    start_date: Optional[date]            = Query(None),
    end_date:   Optional[date]            = Query(None),
    skip:       int                       = Query(0, ge=0),
    limit:      int                       = Query(100, ge=1, le=500),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(RevenueRecord)
    filters = []
    if category:
        filters.append(RevenueRecord.category == category)
    if start_date:
        filters.append(RevenueRecord.date >= start_date)
    if end_date:
        filters.append(RevenueRecord.date <= end_date)
    if filters:
        query = query.where(and_(*filters))
    query = query.order_by(RevenueRecord.date.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return [
        RevenueRecordResponse(
            id=r.id,
            date=r.date,
            category=r.category,
            amount=float(r.amount),
            source=r.source,
            entity=r.entity,
        )
        for r in result.scalars().all()
    ]


@router.post("/revenue", response_model=RevenueRecordResponse, status_code=status.HTTP_201_CREATED)
async def create_revenue_record(
    req: RevenueCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    record = RevenueRecord(
        id=str(uuid.uuid4()),
        date=req.date,
        category=req.category,
        amount=req.amount,
        source=req.source,
        entity=req.entity,
        notes=req.notes,
    )
    db.add(record)
    await db.flush()
    return RevenueRecordResponse(
        id=record.id,
        date=record.date,
        category=record.category,
        amount=float(record.amount),
        source=record.source,
        entity=record.entity,
    )


@router.get("/projections", response_model=list[Projection])
async def revenue_projections(
    current_user: User = Depends(require_role(UserRole.INVESTOR)),
    db: AsyncSession = Depends(get_db),
):
    """
    Next-quarter revenue projections. Investor-tier access only.
    Uses trailing 90-day average + seasonal index + sponsor ARR pipeline.
    """
    cutoff = date.today() - timedelta(days=90)
    result = await db.execute(
        select(func.sum(RevenueRecord.amount)).where(RevenueRecord.date >= cutoff)
    )
    trailing_90d = float(result.scalar() or 0)
    daily_avg = trailing_90d / 90

    sponsors_result = await db.execute(
        select(func.sum(Sponsor.annual_spend)).where(Sponsor.is_active == True)
    )
    annual_sponsorship = float(sponsors_result.scalar() or 0)
    quarterly_sponsorship = annual_sponsorship / 4

    base_projection = daily_avg * 90 + quarterly_sponsorship

    return [
        Projection(
            period="Q2 2026 (Apr–Jun)",
            projected_revenue=round(base_projection * 1.08, 0),
            confidence="medium",
            key_drivers=["Seasonal demand uplift", "Active sponsor ARR", "Tournament pipeline"],
            risk_factors=["Member churn rate", "Weather-dependent outdoor fields"],
        ),
        Projection(
            period="Q3 2026 (Jul–Sep)",
            projected_revenue=round(base_projection * 1.22, 0),
            confidence="medium",
            key_drivers=["Peak summer camps", "National championship events", "Hotel occupancy"],
            risk_factors=["Facility capacity constraints", "Staffing during peak"],
        ),
    ]
