"""
Events router — tournaments, leagues, camps, corporate events.

Endpoints:
  GET    /api/events/           → list events (all authenticated)
  POST   /api/events/           → create event (staff+)
  GET    /api/events/upcoming   → future events, optional sport filter
  GET    /api/events/stats      → revenue + attendance summary (staff+)
  GET    /api/events/{id}       → single event
  PATCH  /api/events/{id}       → update event (staff+)
  DELETE /api/events/{id}       → cancel event (admin)
  POST   /api/events/{id}/attendance → record actual attendance (staff+)
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from pydantic import BaseModel, Field
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
import uuid

from core.database import get_db
from core.auth import require_role, get_current_user
from models.user import User, UserRole
from models.domain import Event, EventCategory

router = APIRouter()


# ── Schemas ───────────────────────────────────────────────────────────────────

class EventCreate(BaseModel):
    name:                str           = Field(..., min_length=1, max_length=255)
    category:            EventCategory
    sport:               str           = Field(..., max_length=100)
    facility_id:         Optional[str] = None
    start_date:          date
    end_date:            date
    expected_attendance: Optional[int] = None
    organizer:           Optional[str] = None
    notes:               Optional[str] = None


class EventUpdate(BaseModel):
    name:                Optional[str]           = None
    category:            Optional[EventCategory] = None
    sport:               Optional[str]           = None
    facility_id:         Optional[str]           = None
    start_date:          Optional[date]          = None
    end_date:            Optional[date]          = None
    expected_attendance: Optional[int]           = None
    actual_attendance:   Optional[int]           = None
    organizer:           Optional[str]           = None
    revenue:             Optional[Decimal]       = None
    status:              Optional[str]           = None
    notes:               Optional[str]           = None


class AttendanceUpdate(BaseModel):
    actual_attendance: int = Field(..., ge=0)
    revenue:           Optional[Decimal] = None


class EventResponse(BaseModel):
    id:                  str
    name:                str
    category:            EventCategory
    sport:               str
    facility_id:         Optional[str]
    start_date:          date
    end_date:            date
    duration_days:       int
    expected_attendance: Optional[int]
    actual_attendance:   Optional[int]
    organizer:           Optional[str]
    revenue:             float
    status:              str

    model_config = {"from_attributes": True}


class EventStats(BaseModel):
    total_events:          int
    upcoming_events:       int
    completed_events:      int
    total_revenue:         float
    total_attendance:      int
    avg_revenue_per_event: float
    top_sport:             Optional[str]
    top_category:          Optional[str]


# ── Helper ────────────────────────────────────────────────────────────────────

def _to_response(e: Event) -> EventResponse:
    return EventResponse(
        id=e.id,
        name=e.name,
        category=e.category,
        sport=e.sport,
        facility_id=e.facility_id,
        start_date=e.start_date,
        end_date=e.end_date,
        duration_days=max(1, (e.end_date - e.start_date).days + 1),
        expected_attendance=e.expected_attendance,
        actual_attendance=e.actual_attendance,
        organizer=e.organizer,
        revenue=float(e.revenue or 0),
        status=e.status,
    )


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/stats", response_model=EventStats)
async def event_stats(
    year: Optional[int] = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Revenue and attendance KPIs. Optional year filter."""
    query = select(Event)
    if year:
        query = query.where(func.extract("year", Event.start_date) == year)
    result = await db.execute(query)
    events = result.scalars().all()

    today = date.today()
    upcoming = [e for e in events if e.start_date > today]
    completed = [e for e in events if e.status == "completed"]
    total_rev = sum(float(e.revenue or 0) for e in events)
    total_att = sum(e.actual_attendance or 0 for e in events)

    # Top sport by count
    from collections import Counter
    sport_counts = Counter(e.sport for e in events)
    cat_counts = Counter(e.category.value for e in events)
    top_sport = sport_counts.most_common(1)[0][0] if sport_counts else None
    top_cat = cat_counts.most_common(1)[0][0] if cat_counts else None

    return EventStats(
        total_events=len(events),
        upcoming_events=len(upcoming),
        completed_events=len(completed),
        total_revenue=round(total_rev, 2),
        total_attendance=total_att,
        avg_revenue_per_event=round(total_rev / len(events), 2) if events else 0.0,
        top_sport=top_sport,
        top_category=top_cat,
    )


@router.get("/upcoming", response_model=list[EventResponse])
async def upcoming_events(
    sport:    Optional[str]           = Query(None),
    category: Optional[EventCategory] = Query(None),
    limit:    int                     = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Future events, optionally filtered by sport or category."""
    filters = [Event.start_date >= date.today()]
    if sport:
        filters.append(Event.sport.ilike(f"%{sport}%"))
    if category:
        filters.append(Event.category == category)
    result = await db.execute(
        select(Event)
        .where(and_(*filters))
        .order_by(Event.start_date)
        .limit(limit)
    )
    return [_to_response(e) for e in result.scalars().all()]


@router.get("/", response_model=list[EventResponse])
async def list_events(
    category:  Optional[EventCategory] = Query(None),
    sport:     Optional[str]           = Query(None),
    status:    Optional[str]           = Query(None),
    skip:      int                     = Query(0, ge=0),
    limit:     int                     = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Event)
    filters = []
    if category:
        filters.append(Event.category == category)
    if sport:
        filters.append(Event.sport.ilike(f"%{sport}%"))
    if status:
        filters.append(Event.status == status)
    if filters:
        query = query.where(and_(*filters))
    query = query.order_by(Event.start_date.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return [_to_response(e) for e in result.scalars().all()]


@router.post("/", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
async def create_event(
    req: EventCreate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    if req.end_date < req.start_date:
        raise HTTPException(status_code=422, detail="end_date must be >= start_date")
    event = Event(
        id=str(uuid.uuid4()),
        name=req.name,
        category=req.category,
        sport=req.sport,
        facility_id=req.facility_id,
        start_date=req.start_date,
        end_date=req.end_date,
        expected_attendance=req.expected_attendance,
        organizer=req.organizer,
        notes=req.notes,
        revenue=Decimal("0.00"),
        status="upcoming",
    )
    db.add(event)
    await db.flush()
    return _to_response(event)


@router.get("/{event_id}", response_model=EventResponse)
async def get_event(
    event_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    event = await db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return _to_response(event)


@router.patch("/{event_id}", response_model=EventResponse)
async def update_event(
    event_id: str,
    req: EventUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    event = await db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    for field, value in req.model_dump(exclude_none=True).items():
        setattr(event, field, value)
    await db.flush()
    return _to_response(event)


@router.post("/{event_id}/attendance", response_model=EventResponse)
async def record_attendance(
    event_id: str,
    req: AttendanceUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Record post-event actual attendance and revenue. Sets status to completed."""
    event = await db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    event.actual_attendance = req.actual_attendance
    if req.revenue is not None:
        event.revenue = req.revenue
    event.status = "completed"
    await db.flush()
    return _to_response(event)


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_event(
    event_id: str,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    event = await db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    event.status = "cancelled"
    await db.flush()
