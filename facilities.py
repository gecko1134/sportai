"""
Facilities router — NXS campus facility inventory, availability, utilization.

Endpoints:
  GET    /api/facilities/           → list all facilities
  POST   /api/facilities/           → create facility (admin)
  GET    /api/facilities/campus     → full NXS campus spec
  GET    /api/facilities/{id}       → single facility
  PATCH  /api/facilities/{id}       → update facility (admin)
  GET    /api/facilities/{id}/availability → hourly availability grid for a date
  GET    /api/facilities/{id}/utilization  → utilization % for a period (staff+)
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from pydantic import BaseModel, Field
from datetime import date, time, timedelta
from typing import Optional
import uuid

from core.database import get_db
from core.auth import require_role, get_current_user
from models.user import User, UserRole
from models.domain import Facility, FacilityType, Booking, BookingStatus

router = APIRouter()

# Operating hours — 06:00–22:00, 1-hour slots = 16 slots
OPEN_HOUR  = 6
CLOSE_HOUR = 22
SLOTS_PER_DAY = CLOSE_HOUR - OPEN_HOUR  # 16

# Concurrent booking capacity per facility type
FACILITY_CAPACITY = {
    FacilityType.LARGE_DOME:    8,
    FacilityType.SMALLER_DOME:  4,
    FacilityType.HEALTH_CENTER: 2,
    FacilityType.OUTDOOR_SOCCER: 2,
    FacilityType.HOCKEY_RINK:   1,
    FacilityType.CAMPGROUND:    10,
}


# ── Schemas ───────────────────────────────────────────────────────────────────

class FacilityCreate(BaseModel):
    name:          str         = Field(..., min_length=1, max_length=255)
    type:          FacilityType
    sqft:          Optional[int] = None
    capacity:      Optional[int] = None
    ffe_elevation: Optional[int] = None
    dimensions:    Optional[str] = None


class FacilityUpdate(BaseModel):
    name:          Optional[str]          = None
    sqft:          Optional[int]          = None
    capacity:      Optional[int]          = None
    is_active:     Optional[bool]         = None
    ffe_elevation: Optional[int]          = None
    dimensions:    Optional[str]          = None


class FacilityResponse(BaseModel):
    id:            str
    name:          str
    type:          FacilityType
    sqft:          Optional[int]
    capacity:      Optional[int]
    is_active:     bool
    ffe_elevation: Optional[int]
    dimensions:    Optional[str]

    model_config = {"from_attributes": True}


class HourlySlot(BaseModel):
    hour:          int
    label:         str           # "06:00–07:00"
    booked_count:  int
    capacity:      int
    available:     bool
    utilization:   float


class AvailabilityGrid(BaseModel):
    facility_id:   str
    facility_name: str
    date:          date
    slots:         list[HourlySlot]
    daily_util:    float          # weighted average utilization


class UtilizationSummary(BaseModel):
    facility_id:      str
    facility_name:    str
    period_start:     date
    period_end:       date
    avg_utilization:  float
    peak_hour:        Optional[int]
    peak_day_of_week: Optional[str]
    total_bookings:   int
    total_revenue:    float


class CampusSpec(BaseModel):
    address:        str
    isg_project:    str
    plan_date:      str
    facilities:     list[FacilityResponse]
    total_indoor_sqft: int
    hotel_units:    int
    apartment_units: int
    parking_total:  int
    outdoor_soccer_fields: int


# ── Helper ────────────────────────────────────────────────────────────────────

def _to_response(f: Facility) -> FacilityResponse:
    return FacilityResponse(
        id=f.id,
        name=f.name,
        type=f.type,
        sqft=f.sqft,
        capacity=f.capacity,
        is_active=f.is_active,
        ffe_elevation=f.ffe_elevation,
        dimensions=f.dimensions,
    )


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/campus", response_model=CampusSpec)
async def campus_spec(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Full NXS campus specification (ISG April 2026). Used in investor and public pages."""
    result = await db.execute(select(Facility).order_by(Facility.type))
    facilities = result.scalars().all()
    return CampusSpec(
        address="704 Kirkus Street, Proctor, MN 55810",
        isg_project="24688001",
        plan_date="April 2026",
        facilities=[_to_response(f) for f in facilities],
        total_indoor_sqft=244200,
        hotel_units=85,
        apartment_units=40,
        parking_total=1656,
        outdoor_soccer_fields=2,
    )


@router.get("/", response_model=list[FacilityResponse])
async def list_facilities(
    type:      Optional[FacilityType] = Query(None),
    is_active: bool                   = Query(True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Facility).where(Facility.is_active == is_active)
    if type:
        query = query.where(Facility.type == type)
    result = await db.execute(query.order_by(Facility.name))
    return [_to_response(f) for f in result.scalars().all()]


@router.post("/", response_model=FacilityResponse, status_code=status.HTTP_201_CREATED)
async def create_facility(
    req: FacilityCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    facility = Facility(
        id=str(uuid.uuid4()),
        name=req.name,
        type=req.type,
        sqft=req.sqft,
        capacity=req.capacity or FACILITY_CAPACITY.get(req.type),
        ffe_elevation=req.ffe_elevation,
        dimensions=req.dimensions,
        is_active=True,
    )
    db.add(facility)
    await db.flush()
    return _to_response(facility)


@router.get("/{facility_id}", response_model=FacilityResponse)
async def get_facility(
    facility_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    facility = await db.get(Facility, facility_id)
    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")
    return _to_response(facility)


@router.patch("/{facility_id}", response_model=FacilityResponse)
async def update_facility(
    facility_id: str,
    req: FacilityUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    facility = await db.get(Facility, facility_id)
    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")
    for field, value in req.model_dump(exclude_none=True).items():
        setattr(facility, field, value)
    await db.flush()
    return _to_response(facility)


@router.get("/{facility_id}/availability", response_model=AvailabilityGrid)
async def facility_availability(
    facility_id: str,
    target_date: date = Query(default_factory=date.today),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Hourly availability grid for a facility on a given date."""
    facility = await db.get(Facility, facility_id)
    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")

    cap = FACILITY_CAPACITY.get(facility.type, 1)

    # Load all confirmed bookings for this facility on this date
    result = await db.execute(
        select(Booking).where(
            and_(
                Booking.facility_id == facility_id,
                Booking.booking_date == target_date,
                Booking.status == BookingStatus.CONFIRMED,
            )
        )
    )
    bookings = result.scalars().all()

    # Build hour → booking count map
    hour_counts: dict[int, int] = {h: 0 for h in range(OPEN_HOUR, CLOSE_HOUR)}
    for b in bookings:
        start_h = b.start_time.hour
        end_h = min(start_h + (b.duration_mins // 60), CLOSE_HOUR)
        for h in range(start_h, end_h):
            if h in hour_counts:
                hour_counts[h] += 1

    slots = []
    for h in range(OPEN_HOUR, CLOSE_HOUR):
        booked = hour_counts[h]
        util = booked / cap
        slots.append(HourlySlot(
            hour=h,
            label=f"{h:02d}:00–{h+1:02d}:00",
            booked_count=booked,
            capacity=cap,
            available=booked < cap,
            utilization=round(min(util, 1.0), 3),
        ))

    daily_util = sum(s.utilization for s in slots) / len(slots) if slots else 0.0

    return AvailabilityGrid(
        facility_id=facility_id,
        facility_name=facility.name,
        date=target_date,
        slots=slots,
        daily_util=round(daily_util, 3),
    )


@router.get("/{facility_id}/utilization", response_model=UtilizationSummary)
async def facility_utilization(
    facility_id: str,
    start_date:  date = Query(default_factory=lambda: date.today() - timedelta(days=30)),
    end_date:    date = Query(default_factory=date.today),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Utilization summary over a date range. Peak hour/day analysis."""
    facility = await db.get(Facility, facility_id)
    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")

    result = await db.execute(
        select(Booking).where(
            and_(
                Booking.facility_id == facility_id,
                Booking.booking_date >= start_date,
                Booking.booking_date <= end_date,
                Booking.status == BookingStatus.CONFIRMED,
            )
        )
    )
    bookings = result.scalars().all()
    cap = FACILITY_CAPACITY.get(facility.type, 1)
    days = (end_date - start_date).days + 1
    total_slots = days * SLOTS_PER_DAY * cap

    total_booked_slot_hours = sum(b.duration_mins // 60 for b in bookings)
    avg_util = total_booked_slot_hours / total_slots if total_slots > 0 else 0.0

    # Peak hour
    from collections import Counter
    hour_counts = Counter(b.start_time.hour for b in bookings)
    day_counts = Counter(b.booking_date.strftime("%A") for b in bookings)
    peak_hour = hour_counts.most_common(1)[0][0] if hour_counts else None
    peak_day = day_counts.most_common(1)[0][0] if day_counts else None

    total_rev = sum(float(b.final_price) for b in bookings)

    return UtilizationSummary(
        facility_id=facility_id,
        facility_name=facility.name,
        period_start=start_date,
        period_end=end_date,
        avg_utilization=round(min(avg_util, 1.0), 4),
        peak_hour=peak_hour,
        peak_day_of_week=peak_day,
        total_bookings=len(bookings),
        total_revenue=round(total_rev, 2),
    )
