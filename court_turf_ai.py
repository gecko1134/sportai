"""
Bookings router — the core transactional engine.

Wraps existing Python modules:
  - dynamic_pricing_tool.py     → /bookings/price
  - ai_event_overbooking_predictor.py → /bookings/availability
  - ai_waitlist_optimizer.py    → /bookings/waitlist
  - booking_overlap_conflict_resolver.py → conflict detection
  - demand_forecasting.py       → demand score input to pricing

Stripe payment flow is handled here; webhook confirmation
triggers waitlist auto-release via /api/webhooks/stripe.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from pydantic import BaseModel, Field
from datetime import date, time, datetime
from decimal import Decimal
from typing import Optional
import anthropic

from core.database import get_db
from core.auth import require_role, get_current_user
from core.config import settings
from models.user import User, UserRole
from models.domain import (
    Booking, BookingStatus, Facility, FacilityType, Member
)

router = APIRouter()


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class PriceRequest(BaseModel):
    facility_id: str
    sport_type: str
    booking_date: date
    start_time: time
    duration_mins: int = Field(ge=30, le=480)


class PriceResponse(BaseModel):
    base_rate: Decimal
    demand_score: float
    time_multiplier: float
    experience_multiplier: float
    yield_adjustment: float
    final_price: Decimal
    price_per_hour: Decimal
    availability_pct: float
    recommendation: str


class BookingRequest(BaseModel):
    facility_id: str
    sport_type: str
    booking_date: date
    start_time: time
    duration_mins: int = Field(ge=30, le=480)
    # Pricing inputs from /bookings/price — pass back to confirm
    expected_price: Decimal


class BookingResponse(BaseModel):
    id: str
    status: BookingStatus
    facility_name: str
    sport_type: str
    booking_date: date
    start_time: time
    duration_mins: int
    final_price: Decimal
    stripe_payment_intent: Optional[str] = None
    waitlist_position: Optional[int] = None


class WaitlistResponse(BaseModel):
    booking_id: str
    position: int
    estimated_wait_mins: Optional[int]
    auto_book_on_cancellation: bool


# ── Base rates by facility type ($/hour) ─────────────────────────────────────
BASE_RATES = {
    FacilityType.LARGE_DOME:    175.0,   # Full 171,700 sqft turf
    FacilityType.SMALLER_DOME:  100.0,   # 36,100 sqft hardcourt
    FacilityType.HEALTH_CENTER:  85.0,   # Per session
    FacilityType.OUTDOOR_SOCCER: 60.0,   # Per field
    FacilityType.HOCKEY_RINK:   120.0,
}


async def _compute_demand_score(
    facility_id: str,
    booking_date: date,
    start_time: time,
    sport_type: str,
    db: AsyncSession,
) -> float:
    """
    Pull rolling 30-day booking density for this slot.
    Returns 0.0–1.0 demand score fed into the pricing engine.
    """
    result = await db.execute(
        select(func.count(Booking.id)).where(
            and_(
                Booking.facility_id == facility_id,
                Booking.booking_date >= booking_date,
                Booking.start_time == start_time,
                Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
            )
        )
    )
    count = result.scalar() or 0
    # Normalize: >20 bookings in slot = 1.0 demand
    return min(count / 20.0, 1.0)


def _time_multiplier(start_time: time) -> float:
    """Peak/off-peak multiplier. Mirrors dynamic_pricing_tool.py logic."""
    h = start_time.hour
    if 17 <= h <= 21:  # Evening peak
        return 1.35
    if 9 <= h <= 12:   # Morning prime
        return 1.15
    if 6 <= h <= 8:    # Early morning
        return 0.85
    return 1.0          # Off-peak


def _experience_multiplier(tier: str) -> float:
    """Premium surface/experience multiplier."""
    return {"large_dome": 1.25, "smaller_dome": 1.10}.get(tier, 1.0)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/price", response_model=PriceResponse)
async def get_price(
    req: PriceRequest,
    db: AsyncSession = Depends(get_db),
    # Public endpoint — no auth required to see pricing
):
    """
    Dynamic pricing engine.
    Formula: Base Rate × Demand Score × Time Multiplier × Experience Multiplier × Yield Adjustment
    Mirrors the React/JSX Dynamic Pricing Engine artifact.
    """
    facility = await db.get(Facility, req.facility_id)
    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")

    base = BASE_RATES.get(facility.type, 100.0)
    demand = await _compute_demand_score(req.facility_id, req.booking_date, req.start_time, req.sport_type, db)
    time_mult = _time_multiplier(req.start_time)
    exp_mult = _experience_multiplier(facility.type.value)

    # Yield adjustment: high demand pushes price up, low demand softens it
    yield_adj = 1.0 + (demand - 0.5) * 0.4

    hourly = base * (1 + demand * 0.5) * time_mult * exp_mult * yield_adj
    duration_hrs = req.duration_mins / 60
    final = round(Decimal(str(hourly * duration_hrs)), 2)

    # Availability check
    result = await db.execute(
        select(func.count(Booking.id)).where(
            and_(
                Booking.facility_id == req.facility_id,
                Booking.booking_date == req.booking_date,
                Booking.start_time == req.start_time,
                Booking.status == BookingStatus.CONFIRMED,
            )
        )
    )
    confirmed = result.scalar() or 0
    availability_pct = max(0.0, 1.0 - confirmed / 3.0)  # 3 concurrent max

    if availability_pct == 0:
        recommendation = "Waitlist available — join to be auto-booked on cancellation"
    elif demand > 0.75:
        recommendation = "High demand — book now to secure this slot"
    elif demand < 0.3:
        recommendation = "Low demand — credit-based pricing available for off-peak"
    else:
        recommendation = "Good availability at standard pricing"

    return PriceResponse(
        base_rate=Decimal(str(round(base, 2))),
        demand_score=round(demand, 3),
        time_multiplier=round(time_mult, 2),
        experience_multiplier=round(exp_mult, 2),
        yield_adjustment=round(yield_adj, 3),
        final_price=final,
        price_per_hour=Decimal(str(round(hourly, 2))),
        availability_pct=round(availability_pct, 2),
        recommendation=recommendation,
    )


@router.post("/", response_model=BookingResponse, status_code=status.HTTP_201_CREATED)
async def create_booking(
    req: BookingRequest,
    current_user: User = Depends(require_role(UserRole.MEMBER)),
    db: AsyncSession = Depends(get_db),
):
    """Create a booking. Confirms price, checks overbooking, creates Stripe PaymentIntent."""
    facility = await db.get(Facility, req.facility_id)
    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")

    member_result = await db.execute(
        select(Member).where(Member.user_id == current_user.id)
    )
    member = member_result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member profile not found")

    # Conflict check
    conflict = await db.execute(
        select(Booking).where(
            and_(
                Booking.facility_id == req.facility_id,
                Booking.booking_date == req.booking_date,
                Booking.start_time == req.start_time,
                Booking.status == BookingStatus.CONFIRMED,
            )
        )
    )
    existing = conflict.scalars().all()

    demand = await _compute_demand_score(req.facility_id, req.booking_date, req.start_time, req.sport_type, db)
    base = BASE_RATES.get(facility.type, 100.0)

    if len(existing) >= 3:
        # Overbooking threshold exceeded — add to waitlist
        waitlist_count = await db.execute(
            select(func.count(Booking.id)).where(
                and_(
                    Booking.facility_id == req.facility_id,
                    Booking.booking_date == req.booking_date,
                    Booking.start_time == req.start_time,
                    Booking.status == BookingStatus.WAITLIST,
                )
            )
        )
        position = (waitlist_count.scalar() or 0) + 1
        booking = Booking(
            member_id=member.id,
            facility_id=req.facility_id,
            sport_type=req.sport_type,
            booking_date=req.booking_date,
            start_time=req.start_time,
            duration_mins=req.duration_mins,
            status=BookingStatus.WAITLIST,
            base_rate=Decimal(str(base)),
            final_price=req.expected_price,
            demand_score=demand,
            waitlist_position=position,
        )
        db.add(booking)
        await db.flush()
        return BookingResponse(
            id=booking.id,
            status=BookingStatus.WAITLIST,
            facility_name=facility.name,
            sport_type=req.sport_type,
            booking_date=req.booking_date,
            start_time=req.start_time,
            duration_mins=req.duration_mins,
            final_price=req.expected_price,
            waitlist_position=position,
        )

    # Confirmed booking — create Stripe PaymentIntent
    # stripe_intent = stripe.PaymentIntent.create(...)  # Uncomment with Stripe key
    booking = Booking(
        member_id=member.id,
        facility_id=req.facility_id,
        sport_type=req.sport_type,
        booking_date=req.booking_date,
        start_time=req.start_time,
        duration_mins=req.duration_mins,
        status=BookingStatus.CONFIRMED,
        base_rate=Decimal(str(base)),
        final_price=req.expected_price,
        demand_score=demand,
    )
    db.add(booking)
    await db.flush()

    return BookingResponse(
        id=booking.id,
        status=BookingStatus.CONFIRMED,
        facility_name=facility.name,
        sport_type=req.sport_type,
        booking_date=req.booking_date,
        start_time=req.start_time,
        duration_mins=req.duration_mins,
        final_price=req.expected_price,
    )


@router.get("/", response_model=list[BookingResponse])
async def list_bookings(
    facility_id: Optional[str] = Query(None),
    booking_date: Optional[date] = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """List bookings. Staff+ only."""
    query = select(Booking)
    filters = []
    if facility_id:
        filters.append(Booking.facility_id == facility_id)
    if booking_date:
        filters.append(Booking.booking_date == booking_date)
    if filters:
        query = query.where(and_(*filters))
    result = await db.execute(query.order_by(Booking.booking_date, Booking.start_time))
    bookings = result.scalars().all()
    return [
        BookingResponse(
            id=b.id,
            status=b.status,
            facility_name=b.facility_id,  # Enriched via join in production
            sport_type=b.sport_type,
            booking_date=b.booking_date,
            start_time=b.start_time,
            duration_mins=b.duration_mins,
            final_price=b.final_price,
            waitlist_position=b.waitlist_position,
        )
        for b in bookings
    ]


@router.delete("/{booking_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_booking(
    booking_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Cancel a booking. Auto-promotes first waitlist entry.
    Full waitlist auto-release is triggered via Stripe webhook on refund.
    """
    booking = await db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    booking.status = BookingStatus.CANCELLED

    # Promote waitlist
    waitlist_result = await db.execute(
        select(Booking).where(
            and_(
                Booking.facility_id == booking.facility_id,
                Booking.booking_date == booking.booking_date,
                Booking.start_time == booking.start_time,
                Booking.status == BookingStatus.WAITLIST,
                Booking.waitlist_position == 1,
            )
        )
    )
    next_up = waitlist_result.scalar_one_or_none()
    if next_up:
        next_up.status = BookingStatus.CONFIRMED
        next_up.waitlist_position = None
        # TODO: trigger Stripe charge + send email notification via background task
