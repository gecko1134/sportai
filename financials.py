"""
Reports router — on-demand and scheduled analytics exports.

Endpoints:
  GET /api/reports/revenue          → revenue summary report (staff+)
  GET /api/reports/utilization      → facility utilization report (staff+)
  GET /api/reports/membership       → member enrollment + churn report (staff+)
  GET /api/reports/sponsor-exposure → sponsor MVE / impressions report (staff+)
  GET /api/reports/grant-pipeline   → grant pipeline status report (staff+)
  GET /api/reports/investor         → investor-ready KPI pack (investor+)
  GET /api/reports/tourism          → tourism economic impact summary (staff+)
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from pydantic import BaseModel
from datetime import date, timedelta, datetime
from typing import Optional

from core.database import get_db
from core.auth import require_role
from models.user import User, UserRole
from models.domain import (
    RevenueRecord, RevenueCategory,
    Booking, BookingStatus,
    Member, MembershipTier, MEMBERSHIP_RATES,
    Sponsor, SponsorTier, SPONSOR_RATES,
    Grant, GrantStatus,
    Event, EventCategory,
)

router = APIRouter()


# ── Schemas ───────────────────────────────────────────────────────────────────

class RevenueReport(BaseModel):
    period:          str
    total_revenue:   float
    by_category:     dict
    top_category:    str
    yoy_growth:      Optional[float]
    generated_at:    datetime


class UtilizationReport(BaseModel):
    period:              str
    total_bookings:      int
    confirmed_bookings:  int
    cancellation_rate:   float
    waitlist_conversions: int
    peak_sport:          Optional[str]
    avg_booking_value:   float
    total_booking_revenue: float
    generated_at:        datetime


class MembershipReport(BaseModel):
    period:             str
    new_enrollments:    int
    total_active:       int
    tier_breakdown:     dict
    mrr:                float
    avg_churn_score:    Optional[float]
    at_risk_count:      int
    estimated_ltv_pool: float
    generated_at:       datetime


class SponsorExposureReport(BaseModel):
    period:             str
    total_sponsors:     int
    total_arr:          float
    avg_engagement:     Optional[float]
    contracts_expiring_90d: int
    high_risk_count:    int
    pipeline_value:     float
    generated_at:       datetime


class GrantPipelineReport(BaseModel):
    period:              str
    total_in_pipeline:   int
    total_awarded_ytd:   float
    total_requested:     float
    win_rate:            Optional[float]
    weighted_value:      float
    expiring_30d:        int
    generated_at:        datetime


class InvestorKPIPack(BaseModel):
    as_of:               date
    revenue_ytd:         float
    revenue_run_rate:    float
    mrr:                 float
    arr_target:          float
    active_members:      int
    active_sponsors:     int
    sponsor_arr:         float
    grants_awarded_ytd:  float
    facility_utilization_avg: float
    churn_risk_pct:      Optional[float]
    events_ytd:          int
    campus_sqft:         int
    generated_at:        datetime


class TourismImpactReport(BaseModel):
    period:                 str
    total_event_attendees:  int
    estimated_visitor_days: float
    hotel_room_nights:      int          # assumes 35% of out-of-town at 1.8 nights avg
    estimated_local_spend:  float        # $180/visitor/day tourism multiplier
    direct_revenue:         float
    total_economic_impact:  float
    generated_at:           datetime


# ── Helper ────────────────────────────────────────────────────────────────────

def _period_label(start: date, end: date) -> str:
    return f"{start.isoformat()} to {end.isoformat()}"


STATUS_PROBABILITY = {
    GrantStatus.IDENTIFIED:   0.15,
    GrantStatus.DRAFTING:     0.25,
    GrantStatus.SUBMITTED:    0.45,
    GrantStatus.UNDER_REVIEW: 0.65,
    GrantStatus.AWARDED:      1.00,
    GrantStatus.DECLINED:     0.00,
    GrantStatus.RENEWED:      0.90,
}


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/revenue", response_model=RevenueReport)
async def revenue_report(
    start_date: date = Query(default_factory=lambda: date.today().replace(day=1)),
    end_date:   date = Query(default_factory=date.today),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(RevenueRecord.category, func.sum(RevenueRecord.amount))
        .where(and_(RevenueRecord.date >= start_date, RevenueRecord.date <= end_date))
        .group_by(RevenueRecord.category)
    )
    rows = result.all()
    by_cat = {r[0].value: round(float(r[1]), 2) for r in rows}
    total = sum(by_cat.values())
    top = max(by_cat, key=by_cat.get) if by_cat else "none"

    return RevenueReport(
        period=_period_label(start_date, end_date),
        total_revenue=round(total, 2),
        by_category=by_cat,
        top_category=top,
        yoy_growth=None,
        generated_at=datetime.utcnow(),
    )


@router.get("/utilization", response_model=UtilizationReport)
async def utilization_report(
    start_date: date = Query(default_factory=lambda: date.today() - timedelta(days=30)),
    end_date:   date = Query(default_factory=date.today),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Booking).where(
            and_(Booking.booking_date >= start_date, Booking.booking_date <= end_date)
        )
    )
    bookings = result.scalars().all()

    confirmed   = [b for b in bookings if b.status == BookingStatus.CONFIRMED]
    cancelled   = [b for b in bookings if b.status == BookingStatus.CANCELLED]
    waitlist    = [b for b in bookings if b.status == BookingStatus.WAITLIST]
    converted_wl = sum(1 for b in confirmed if b.waitlist_position is not None)

    cancel_rate = len(cancelled) / len(bookings) if bookings else 0.0
    total_rev   = sum(float(b.final_price) for b in confirmed)
    avg_val     = total_rev / len(confirmed) if confirmed else 0.0

    from collections import Counter
    sport_counts = Counter(b.sport_type for b in confirmed)
    peak_sport = sport_counts.most_common(1)[0][0] if sport_counts else None

    return UtilizationReport(
        period=_period_label(start_date, end_date),
        total_bookings=len(bookings),
        confirmed_bookings=len(confirmed),
        cancellation_rate=round(cancel_rate, 3),
        waitlist_conversions=converted_wl,
        peak_sport=peak_sport,
        avg_booking_value=round(avg_val, 2),
        total_booking_revenue=round(total_rev, 2),
        generated_at=datetime.utcnow(),
    )


@router.get("/membership", response_model=MembershipReport)
async def membership_report(
    start_date: date = Query(default_factory=lambda: date.today().replace(day=1)),
    end_date:   date = Query(default_factory=date.today),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Member))
    members = result.scalars().all()
    active = [m for m in members if m.is_active]
    new_enrollments = sum(1 for m in members if start_date <= m.join_date <= end_date)

    tier_breakdown = {t.value: 0 for t in MembershipTier}
    for m in active:
        tier_breakdown[m.tier.value] += 1

    mrr = sum(MEMBERSHIP_RATES[m.tier] for m in active)
    churn_scores = [float(m.churn_score) for m in active if m.churn_score is not None]
    avg_churn = sum(churn_scores) / len(churn_scores) if churn_scores else None
    at_risk = sum(1 for m in active if m.churn_score and float(m.churn_score) >= 0.65)
    ltv_pool = sum(float(m.lifetime_value or 0) for m in active)

    return MembershipReport(
        period=_period_label(start_date, end_date),
        new_enrollments=new_enrollments,
        total_active=len(active),
        tier_breakdown=tier_breakdown,
        mrr=float(mrr),
        avg_churn_score=round(avg_churn, 3) if avg_churn else None,
        at_risk_count=at_risk,
        estimated_ltv_pool=round(ltv_pool, 2),
        generated_at=datetime.utcnow(),
    )


@router.get("/sponsor-exposure", response_model=SponsorExposureReport)
async def sponsor_exposure_report(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Sponsor))
    sponsors = result.scalars().all()
    active = [s for s in sponsors if s.is_active]
    total_arr = sum(float(s.annual_spend) for s in active)
    eng_scores = [float(s.engagement_score) for s in active if s.engagement_score is not None]
    avg_eng = sum(eng_scores) / len(eng_scores) if eng_scores else None
    today = date.today()
    expiring = sum(1 for s in active if 0 <= (s.contract_end - today).days <= 90)
    high_risk = sum(1 for s in active if s.renewal_risk and float(s.renewal_risk) >= 0.60)
    pipeline_val = sum(
        float(s.annual_spend) * (1.0 - (float(s.renewal_risk) if s.renewal_risk else 0.2))
        for s in active
    )

    return SponsorExposureReport(
        period=f"As of {today.isoformat()}",
        total_sponsors=len(active),
        total_arr=round(total_arr, 2),
        avg_engagement=round(avg_eng, 3) if avg_eng else None,
        contracts_expiring_90d=expiring,
        high_risk_count=high_risk,
        pipeline_value=round(pipeline_val, 2),
        generated_at=datetime.utcnow(),
    )


@router.get("/grant-pipeline", response_model=GrantPipelineReport)
async def grant_pipeline_report(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    today = date.today()
    year_start = today.replace(month=1, day=1)
    result = await db.execute(select(Grant))
    grants = result.scalars().all()

    pipeline = [g for g in grants if g.status not in (GrantStatus.AWARDED, GrantStatus.DECLINED)]
    awarded_ytd = [
        g for g in grants
        if g.status == GrantStatus.AWARDED and g.deadline and g.deadline >= year_start
    ]
    decided = sum(1 for g in grants if g.status in (GrantStatus.AWARDED, GrantStatus.DECLINED))
    won = sum(1 for g in grants if g.status == GrantStatus.AWARDED)
    win_rate = won / decided if decided > 0 else None

    weighted = sum(
        float(g.amount_requested or 0) * STATUS_PROBABILITY.get(g.status, 0)
        for g in pipeline
    )
    expiring = sum(1 for g in pipeline if g.deadline and 0 <= (g.deadline - today).days <= 30)

    return GrantPipelineReport(
        period=f"As of {today.isoformat()}",
        total_in_pipeline=len(pipeline),
        total_awarded_ytd=sum(float(g.amount_awarded or 0) for g in awarded_ytd),
        total_requested=sum(float(g.amount_requested or 0) for g in grants),
        win_rate=round(win_rate, 3) if win_rate is not None else None,
        weighted_value=round(weighted, 2),
        expiring_30d=expiring,
        generated_at=datetime.utcnow(),
    )


@router.get("/investor", response_model=InvestorKPIPack)
async def investor_kpi_pack(
    current_user: User = Depends(require_role(UserRole.INVESTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Full investor KPI pack. Investor-tier access only."""
    today = date.today()
    year_start = today.replace(month=1, day=1)

    # Revenue YTD
    rev_result = await db.execute(
        select(func.sum(RevenueRecord.amount)).where(RevenueRecord.date >= year_start)
    )
    revenue_ytd = float(rev_result.scalar() or 0)
    days_ytd = (today - year_start).days or 1
    run_rate = (revenue_ytd / days_ytd) * 365

    # MRR
    members_result = await db.execute(select(Member).where(Member.is_active == True))
    members = members_result.scalars().all()
    mrr = float(sum(MEMBERSHIP_RATES[m.tier] for m in members))

    # Sponsor ARR
    sponsors_result = await db.execute(select(Sponsor).where(Sponsor.is_active == True))
    sponsors = sponsors_result.scalars().all()
    sponsor_arr = sum(float(s.annual_spend) for s in sponsors)

    # Grants awarded YTD
    grants_result = await db.execute(
        select(func.sum(Grant.amount_awarded)).where(
            and_(Grant.status == GrantStatus.AWARDED, Grant.deadline >= year_start)
        )
    )
    grants_awarded = float(grants_result.scalar() or 0)

    # Events YTD
    events_result = await db.execute(
        select(func.count(Event.id)).where(Event.start_date >= year_start)
    )
    events_ytd = events_result.scalar() or 0

    # Avg facility utilization (confirmed bookings / theoretical max)
    bookings_result = await db.execute(
        select(func.count(Booking.id)).where(
            and_(Booking.booking_date >= year_start, Booking.status == BookingStatus.CONFIRMED)
        )
    )
    total_confirmed = bookings_result.scalar() or 0
    max_possible = days_ytd * 20  # 20 concurrent slots across campus
    avg_util = total_confirmed / max_possible if max_possible > 0 else 0.0

    # Churn risk
    churn_scores = [float(m.churn_score) for m in members if m.churn_score is not None]
    avg_churn = sum(churn_scores) / len(churn_scores) if churn_scores else None

    return InvestorKPIPack(
        as_of=today,
        revenue_ytd=round(revenue_ytd, 2),
        revenue_run_rate=round(run_rate, 2),
        mrr=round(mrr, 2),
        arr_target=12_500_000.0,
        active_members=len(members),
        active_sponsors=len(sponsors),
        sponsor_arr=round(sponsor_arr, 2),
        grants_awarded_ytd=round(grants_awarded, 2),
        facility_utilization_avg=round(min(avg_util, 1.0), 4),
        churn_risk_pct=round(avg_churn, 3) if avg_churn else None,
        events_ytd=events_ytd,
        campus_sqft=244200,
        generated_at=datetime.utcnow(),
    )


@router.get("/tourism", response_model=TourismImpactReport)
async def tourism_impact_report(
    start_date: date = Query(default_factory=lambda: date.today().replace(month=1, day=1)),
    end_date:   date = Query(default_factory=date.today),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Tourism economic impact. Uses Iron Range / DEED grant reporting multipliers:
      - $180/visitor/day local spend
      - 35% of attendees are out-of-town visitors
      - 1.8 avg visitor nights
    """
    result = await db.execute(
        select(Event).where(
            and_(Event.start_date >= start_date, Event.start_date <= end_date)
        )
    )
    events = result.scalars().all()

    total_attendees = sum(e.actual_attendance or e.expected_attendance or 0 for e in events)
    out_of_town = total_attendees * 0.35
    visitor_days = out_of_town * 1.8
    hotel_nights = int(visitor_days)
    local_spend = visitor_days * 180.0
    direct_rev = sum(float(e.revenue or 0) for e in events)
    total_impact = local_spend + direct_rev

    return TourismImpactReport(
        period=_period_label(start_date, end_date),
        total_event_attendees=total_attendees,
        estimated_visitor_days=round(visitor_days, 1),
        hotel_room_nights=hotel_nights,
        estimated_local_spend=round(local_spend, 2),
        direct_revenue=round(direct_rev, 2),
        total_economic_impact=round(total_impact, 2),
        generated_at=datetime.utcnow(),
    )
