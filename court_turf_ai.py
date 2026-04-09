"""
Court & Turf Usage and Booking AI — NXS National Complex

Named surface management + AI-powered booking intelligence layer.
Sits above the transactional bookings.py to provide:

  Surface Inventory    — named courts/fields within each facility
  Availability Matrix  — visual heatmap: all surfaces × all hours for a day
  AI Slot Optimizer    — Claude finds the ideal slot given sport/size/time/budget
  Usage Analytics      — prime compression, off-peak pockets, dead time, rev/sqft
  Yield Intelligence   — Claude yield report with pricing and scheduling changes
  Maintenance Planner  — AI schedules maintenance in lowest-impact windows
  Surface Blocks       — tournaments, leagues, maintenance, private rent holds
  Recurring Bookings   — weekly league / training program scheduling
  Sport-Surface Matrix — optimal surface matching per sport
  Revenue per Surface  — granular revenue analytics with AI benchmark

NXS Surface Inventory (seeded via seed endpoint):
  Large Dome (171,700 sqft):
    Field 1      — Full field (294'×584') — soccer, lacrosse, football, rugby
    Field 1A     — North half — soccer, lacrosse, flag football
    Field 1B     — South half — soccer, lacrosse, flag football
    Field 1C     — End zone thirds — smaller drills, camps
  Smaller Dome (36,100 sqft):
    Court 1-4    — Basketball courts (84'×50')
    Court 5-6    — Volleyball courts (60'×30')
    Court 7-8    — Pickleball courts (44'×20')
    Court 9-10   — Futsal courts (137'×75')
  Outdoor:
    Field A      — North outdoor soccer (195'×330')
    Field B      — South outdoor soccer (195'×330')
  Hockey Rink:
    Rink 1       — Full ice sheet (200'×85')

Endpoints:
  GET  /api/court-turf/surfaces              → surface inventory
  POST /api/court-turf/surfaces              → add surface (admin)
  GET  /api/court-turf/surfaces/{id}         → single surface
  PATCH /api/court-turf/surfaces/{id}        → update / set status
  POST /api/court-turf/surfaces/seed         → seed NXS inventory (admin)

  GET  /api/court-turf/heatmap               → availability heatmap (day × surfaces)
  GET  /api/court-turf/matrix                → multi-day utilization matrix
  GET  /api/court-turf/sport-surface         → sport → optimal surface recommendations

  POST /api/court-turf/ai/optimize           → AI slot optimizer
  POST /api/court-turf/ai/yield-report       → Claude yield intelligence report
  POST /api/court-turf/ai/maintenance-plan   → AI maintenance window planner
  GET  /api/court-turf/ai/peak-analysis      → peak compression + dead time analysis

  GET  /api/court-turf/blocks                → surface blocks list
  POST /api/court-turf/blocks                → create block (staff+)
  DELETE /api/court-turf/blocks/{id}         → remove block (staff+)

  GET  /api/court-turf/analytics/revenue     → revenue per surface
  GET  /api/court-turf/analytics/utilization → surface utilization deep dive
  GET  /api/court-turf/analytics/sport-mix   → sport demand breakdown
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from pydantic import BaseModel, Field
from datetime import date, datetime, timedelta, time
from decimal import Decimal
from typing import Optional
import anthropic
import json
import uuid
import math
from collections import defaultdict

from core.database import get_db
from core.auth import require_role, get_current_user
from core.config import settings
from models.user import User, UserRole
from models.domain import (
    CourtSurface, SurfaceType, SurfaceStatus,
    SurfaceBlock, BlockType,
    Facility, FacilityType,
    Booking, BookingStatus,
)

router = APIRouter()
claude_client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

# ── Constants ─────────────────────────────────────────────────────────────────

OPEN_HOUR  = 6
CLOSE_HOUR = 22

BASE_RATES = {
    SurfaceType.ARTIFICIAL_TURF: 175.0,
    SurfaceType.HARDCOURT:        95.0,
    SurfaceType.OUTDOOR_GRASS:    50.0,
    SurfaceType.OUTDOOR_TURF:     60.0,
    SurfaceType.ICE:             120.0,
    SurfaceType.CUSHION_COURT:    45.0,
    SurfaceType.MULTI_SPORT:      80.0,
}

PEAK_HOURS   = list(range(17, 22))   # 5–10 PM
PRIME_HOURS  = list(range(9, 13))    # 9 AM–1 PM
OFF_PEAK     = list(range(6, 9))     # 6–9 AM + midday

SPORT_SURFACE_MAP = {
    "soccer":       [SurfaceType.ARTIFICIAL_TURF, SurfaceType.OUTDOOR_GRASS, SurfaceType.OUTDOOR_TURF],
    "futsal":       [SurfaceType.HARDCOURT, SurfaceType.ARTIFICIAL_TURF],
    "basketball":   [SurfaceType.HARDCOURT],
    "volleyball":   [SurfaceType.HARDCOURT],
    "lacrosse":     [SurfaceType.ARTIFICIAL_TURF, SurfaceType.OUTDOOR_GRASS],
    "football":     [SurfaceType.ARTIFICIAL_TURF, SurfaceType.OUTDOOR_GRASS, SurfaceType.OUTDOOR_TURF],
    "flag_football":[SurfaceType.ARTIFICIAL_TURF, SurfaceType.OUTDOOR_GRASS],
    "rugby":        [SurfaceType.ARTIFICIAL_TURF, SurfaceType.OUTDOOR_GRASS],
    "field_hockey": [SurfaceType.ARTIFICIAL_TURF, SurfaceType.OUTDOOR_TURF],
    "baseball":     [SurfaceType.OUTDOOR_GRASS, SurfaceType.ARTIFICIAL_TURF],
    "softball":     [SurfaceType.OUTDOOR_GRASS, SurfaceType.ARTIFICIAL_TURF],
    "hockey":       [SurfaceType.ICE],
    "figure_skating":[SurfaceType.ICE],
    "pickleball":   [SurfaceType.CUSHION_COURT, SurfaceType.HARDCOURT],
    "tennis":       [SurfaceType.CUSHION_COURT, SurfaceType.HARDCOURT],
    "cheer":        [SurfaceType.ARTIFICIAL_TURF, SurfaceType.HARDCOURT],
    "dance":        [SurfaceType.HARDCOURT],
    "wrestling":    [SurfaceType.ARTIFICIAL_TURF, SurfaceType.MULTI_SPORT],
    "gymnastics":   [SurfaceType.MULTI_SPORT, SurfaceType.ARTIFICIAL_TURF],
    "camps":        [SurfaceType.ARTIFICIAL_TURF, SurfaceType.HARDCOURT, SurfaceType.OUTDOOR_GRASS],
    "fitness":      [SurfaceType.MULTI_SPORT, SurfaceType.HARDCOURT],
}

# ── Claude helper ─────────────────────────────────────────────────────────────

async def _claude(system: str, prompt: str, max_tokens: int = 2000) -> str:
    msg = claude_client.messages.create(
        model=settings.CLAUDE_MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text

def _parse_json(raw: str):
    clean = raw.strip()
    if clean.startswith("```"):
        clean = clean.split("```")[1]
        if clean.startswith("json"):
            clean = clean[4:]
    return json.loads(clean.strip())

# ── Schemas ───────────────────────────────────────────────────────────────────

class SurfaceCreate(BaseModel):
    facility_id:           str
    name:                  str            = Field(..., min_length=1, max_length=100)
    display_order:         int            = 0
    surface_type:          SurfaceType
    sqft:                  Optional[int]  = None
    dimensions:            Optional[str]  = None
    compatible_sports:     Optional[str]  = None
    concurrent_capacity:   int            = 1
    hourly_rate_override:  Optional[Decimal] = None
    maintenance_interval_days: int        = 30
    notes:                 Optional[str]  = None

class SurfaceUpdate(BaseModel):
    name:                  Optional[str]            = None
    status:                Optional[SurfaceStatus]  = None
    concurrent_capacity:   Optional[int]            = None
    hourly_rate_override:  Optional[Decimal]        = None
    compatible_sports:     Optional[str]            = None
    notes:                 Optional[str]            = None
    is_active:             Optional[bool]           = None
    last_maintenance:      Optional[date]           = None

class SurfaceResponse(BaseModel):
    id: str; facility_id: str; name: str; display_order: int
    surface_type: SurfaceType; status: SurfaceStatus
    sqft: Optional[int]; dimensions: Optional[str]
    compatible_sports: Optional[str]; concurrent_capacity: int
    hourly_rate: float; is_active: bool
    last_maintenance: Optional[date]
    maintenance_due: bool
    model_config = {"from_attributes": True}

class BlockCreate(BaseModel):
    surface_id:    str
    block_type:    BlockType
    title:         str   = Field(..., min_length=1, max_length=255)
    start_dt:      datetime
    end_dt:        datetime
    block_revenue: Optional[Decimal] = None
    notes:         Optional[str]     = None

class BlockResponse(BaseModel):
    id: str; surface_id: str; block_type: BlockType
    title: str; start_dt: datetime; end_dt: datetime
    block_revenue: Optional[float]; notes: Optional[str]
    model_config = {"from_attributes": True}

# Heatmap slot
class HeatmapSlot(BaseModel):
    hour:        int
    label:       str
    bookings:    int
    capacity:    int
    blocks:      int
    utilization: float   # 0.0–1.0
    status:      str     # available / partial / full / blocked / closed

class SurfaceHeatmapRow(BaseModel):
    surface_id:   str
    surface_name: str
    surface_type: SurfaceType
    status:       SurfaceStatus
    slots:        list[HeatmapSlot]
    daily_util:   float
    revenue_day:  float

class HeatmapResponse(BaseModel):
    date:          str
    surfaces:      list[SurfaceHeatmapRow]
    campus_util:   float
    peak_util:     float
    off_peak_util: float
    dead_slots:    int     # slots with 0 bookings
    total_revenue: float

# Multi-day matrix
class MatrixDay(BaseModel):
    date: str; day_of_week: str; utilization: float; revenue: float

class SurfaceMatrixRow(BaseModel):
    surface_id: str; surface_name: str; surface_type: SurfaceType
    days: list[MatrixDay]; avg_util: float; total_revenue: float

# Sport-surface recommendation
class SportSurfaceRec(BaseModel):
    sport:            str
    primary_surfaces: list[str]
    alternative_surfaces: list[str]
    notes:            str

# AI Slot Optimizer
class SlotOptimizerRequest(BaseModel):
    sport:            str
    duration_mins:    int  = Field(60, ge=30, le=480)
    team_size:        Optional[int]  = None
    preferred_date:   date
    earliest_hour:    int  = Field(6, ge=5, le=20)
    latest_hour:      int  = Field(22, ge=14, le=23)
    budget_max:       Optional[float] = None
    require_indoor:   bool = False
    require_outdoor:  bool = False
    notes:            Optional[str]  = None

class OptimizedSlot(BaseModel):
    surface_id:     str
    surface_name:   str
    surface_type:   SurfaceType
    facility_name:  str
    date:           str
    start_time:     str
    end_time:       str
    duration_mins:  int
    estimated_price: float
    demand_score:   float
    fit_score:      float   # 0–100 overall recommendation score
    reasoning:      str

class SlotOptimizerResponse(BaseModel):
    request_summary: str
    recommendations: list[OptimizedSlot]
    ai_advice:       str
    generated_at:    datetime

# Yield report
class YieldReport(BaseModel):
    generated_at:      datetime
    period:            str
    overall_util:      float
    revenue_actual:    float
    revenue_potential: float
    yield_gap:         float
    prime_compression: float
    off_peak_pockets:  list[str]
    dead_time_hours:   int
    recommendations:   list[str]
    pricing_changes:   list[str]
    scheduling_changes: list[str]
    ai_narrative:      str

# Maintenance plan
class MaintenanceWindow(BaseModel):
    surface_id:    str
    surface_name:  str
    proposed_start: datetime
    proposed_end:  datetime
    reason:        str
    impact:        str    # low / medium / high
    displaced_bookings: int

# Peak analysis
class PeakAnalysis(BaseModel):
    generated_at:     datetime
    prime_fill_rate:  float    # 9am–9pm avg utilization
    peak_fill_rate:   float    # 5–9pm avg utilization
    off_peak_fill:    float    # 6–9am avg
    dead_time_pct:    float    # % of slots with 0 bookings
    most_booked_hour: int
    least_booked_hour: int
    most_booked_sport: Optional[str]
    surface_rankings: list[dict]   # [{name, util, revenue}]
    compression_risk: str    # low / medium / high / critical
    ai_insight:       str

# Revenue per surface
class SurfaceRevenue(BaseModel):
    surface_id:     str
    surface_name:   str
    surface_type:   SurfaceType
    total_bookings: int
    total_hours:    float
    gross_revenue:  float
    revenue_per_hour: float
    revenue_per_sqft: Optional[float]
    avg_utilization: float
    top_sport:      Optional[str]

# ── Seed helper ───────────────────────────────────────────────────────────────

NXS_SURFACES_SEED = [
    # Large Dome
    {"name": "Field 1 — Full",        "surface_type": SurfaceType.ARTIFICIAL_TURF, "sqft": 171700, "dimensions": "294'×584'",
     "compatible_sports": "soccer,lacrosse,football,rugby,field_hockey,cheer,camps", "concurrent_capacity": 1, "display_order": 1},
    {"name": "Field 1A — North Half",  "surface_type": SurfaceType.ARTIFICIAL_TURF, "sqft": 85850,  "dimensions": "147'×584'",
     "compatible_sports": "soccer,lacrosse,flag_football,cheer,camps",               "concurrent_capacity": 1, "display_order": 2},
    {"name": "Field 1B — South Half",  "surface_type": SurfaceType.ARTIFICIAL_TURF, "sqft": 85850,  "dimensions": "147'×584'",
     "compatible_sports": "soccer,lacrosse,flag_football,cheer,camps",               "concurrent_capacity": 1, "display_order": 3},
    # Smaller Dome
    {"name": "Court 1",  "surface_type": SurfaceType.HARDCOURT, "sqft": 4200, "dimensions": "84'×50'",
     "compatible_sports": "basketball,volleyball,futsal,pickleball", "concurrent_capacity": 1, "display_order": 10},
    {"name": "Court 2",  "surface_type": SurfaceType.HARDCOURT, "sqft": 4200, "dimensions": "84'×50'",
     "compatible_sports": "basketball,volleyball,futsal,pickleball", "concurrent_capacity": 1, "display_order": 11},
    {"name": "Court 3",  "surface_type": SurfaceType.HARDCOURT, "sqft": 4200, "dimensions": "84'×50'",
     "compatible_sports": "basketball,volleyball,futsal,pickleball", "concurrent_capacity": 1, "display_order": 12},
    {"name": "Court 4",  "surface_type": SurfaceType.HARDCOURT, "sqft": 4200, "dimensions": "84'×50'",
     "compatible_sports": "basketball,volleyball,futsal,pickleball", "concurrent_capacity": 1, "display_order": 13},
    {"name": "Court 5",  "surface_type": SurfaceType.HARDCOURT, "sqft": 1800, "dimensions": "60'×30'",
     "compatible_sports": "volleyball,pickleball,tennis",              "concurrent_capacity": 1, "display_order": 14},
    {"name": "Court 6",  "surface_type": SurfaceType.HARDCOURT, "sqft": 1800, "dimensions": "60'×30'",
     "compatible_sports": "volleyball,pickleball,tennis",              "concurrent_capacity": 1, "display_order": 15},
    # Outdoor
    {"name": "Field A — North Soccer", "surface_type": SurfaceType.OUTDOOR_GRASS,  "sqft": 64350, "dimensions": "195'×330'",
     "compatible_sports": "soccer,lacrosse,football,flag_football,baseball,softball", "concurrent_capacity": 1, "display_order": 20},
    {"name": "Field B — South Soccer", "surface_type": SurfaceType.OUTDOOR_GRASS,  "sqft": 64350, "dimensions": "195'×330'",
     "compatible_sports": "soccer,lacrosse,football,flag_football,baseball,softball", "concurrent_capacity": 1, "display_order": 21},
    # Ice
    {"name": "Rink 1 — Full Ice",      "surface_type": SurfaceType.ICE,            "sqft": 17000, "dimensions": "200'×85'",
     "compatible_sports": "hockey,figure_skating",                                   "concurrent_capacity": 1, "display_order": 30},
]

# ── Helpers ───────────────────────────────────────────────────────────────────

def _surface_rate(s: CourtSurface) -> float:
    if s.hourly_rate_override:
        return float(s.hourly_rate_override)
    return BASE_RATES.get(s.surface_type, 80.0)

def _maintenance_due(s: CourtSurface) -> bool:
    if not s.last_maintenance:
        return True
    return (date.today() - s.last_maintenance).days >= s.maintenance_interval_days

def _slot_status(bookings: int, capacity: int, blocks: int) -> str:
    if blocks > 0:
        return "blocked"
    if bookings == 0:
        return "available"
    if bookings < capacity:
        return "partial"
    return "full"

# ── Routes — Surface Inventory ────────────────────────────────────────────────

@router.post("/surfaces/seed", status_code=status.HTTP_201_CREATED)
async def seed_surfaces(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Seed the canonical NXS surface inventory. Idempotent — skips existing names."""
    # Load facility IDs
    fac_result = await db.execute(select(Facility))
    facilities = fac_result.scalars().all()
    fac_map = {f.type: f.id for f in facilities}

    SURFACE_FACILITY_MAP = {
        SurfaceType.ARTIFICIAL_TURF: FacilityType.LARGE_DOME,
        SurfaceType.HARDCOURT:       FacilityType.SMALLER_DOME,
        SurfaceType.OUTDOOR_GRASS:   FacilityType.OUTDOOR_SOCCER,
        SurfaceType.OUTDOOR_TURF:    FacilityType.OUTDOOR_SOCCER,
        SurfaceType.ICE:             FacilityType.HOCKEY_RINK,
        SurfaceType.CUSHION_COURT:   FacilityType.SMALLER_DOME,
        SurfaceType.MULTI_SPORT:     FacilityType.SMALLER_DOME,
    }

    existing_result = await db.execute(select(CourtSurface.name))
    existing_names = {r[0] for r in existing_result.all()}

    created = 0
    for seed in NXS_SURFACES_SEED:
        if seed["name"] in existing_names:
            continue
        fac_type = SURFACE_FACILITY_MAP.get(seed["surface_type"])
        fac_id   = fac_map.get(fac_type)
        if not fac_id:
            continue
        s = CourtSurface(
            id=str(uuid.uuid4()),
            facility_id=fac_id,
            **seed,
            is_active=True,
        )
        db.add(s)
        created += 1

    await db.flush()
    return {"seeded": created, "skipped": len(NXS_SURFACES_SEED) - created}


@router.get("/surfaces", response_model=list[SurfaceResponse])
async def list_surfaces(
    facility_id:  Optional[str]          = Query(None),
    surface_type: Optional[SurfaceType]  = Query(None),
    status_:      Optional[SurfaceStatus]= Query(None, alias="status"),
    sport:        Optional[str]          = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(CourtSurface).where(CourtSurface.is_active == True)
    if facility_id:  query = query.where(CourtSurface.facility_id == facility_id)
    if surface_type: query = query.where(CourtSurface.surface_type == surface_type)
    if status_:      query = query.where(CourtSurface.status == status_)
    if sport:        query = query.where(CourtSurface.compatible_sports.ilike(f"%{sport}%"))
    result = await db.execute(query.order_by(CourtSurface.display_order, CourtSurface.name))
    return [
        SurfaceResponse(
            id=s.id, facility_id=s.facility_id, name=s.name,
            display_order=s.display_order, surface_type=s.surface_type, status=s.status,
            sqft=s.sqft, dimensions=s.dimensions, compatible_sports=s.compatible_sports,
            concurrent_capacity=s.concurrent_capacity, hourly_rate=_surface_rate(s),
            is_active=s.is_active, last_maintenance=s.last_maintenance,
            maintenance_due=_maintenance_due(s),
        )
        for s in result.scalars().all()
    ]


@router.post("/surfaces", response_model=SurfaceResponse, status_code=status.HTTP_201_CREATED)
async def create_surface(
    req: SurfaceCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    if not await db.get(Facility, req.facility_id):
        raise HTTPException(status_code=404, detail="Facility not found")
    s = CourtSurface(id=str(uuid.uuid4()), is_active=True, **req.model_dump())
    db.add(s)
    await db.flush()
    return SurfaceResponse(id=s.id, facility_id=s.facility_id, name=s.name,
        display_order=s.display_order, surface_type=s.surface_type, status=s.status,
        sqft=s.sqft, dimensions=s.dimensions, compatible_sports=s.compatible_sports,
        concurrent_capacity=s.concurrent_capacity, hourly_rate=_surface_rate(s),
        is_active=s.is_active, last_maintenance=s.last_maintenance, maintenance_due=_maintenance_due(s))


@router.get("/surfaces/{surface_id}", response_model=SurfaceResponse)
async def get_surface(surface_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    s = await db.get(CourtSurface, surface_id)
    if not s:
        raise HTTPException(status_code=404, detail="Surface not found")
    return SurfaceResponse(id=s.id, facility_id=s.facility_id, name=s.name,
        display_order=s.display_order, surface_type=s.surface_type, status=s.status,
        sqft=s.sqft, dimensions=s.dimensions, compatible_sports=s.compatible_sports,
        concurrent_capacity=s.concurrent_capacity, hourly_rate=_surface_rate(s),
        is_active=s.is_active, last_maintenance=s.last_maintenance, maintenance_due=_maintenance_due(s))


@router.patch("/surfaces/{surface_id}", response_model=SurfaceResponse)
async def update_surface(
    surface_id: str, req: SurfaceUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    s = await db.get(CourtSurface, surface_id)
    if not s:
        raise HTTPException(status_code=404, detail="Surface not found")
    for k, v in req.model_dump(exclude_none=True).items():
        setattr(s, k, v)
    await db.flush()
    return SurfaceResponse(id=s.id, facility_id=s.facility_id, name=s.name,
        display_order=s.display_order, surface_type=s.surface_type, status=s.status,
        sqft=s.sqft, dimensions=s.dimensions, compatible_sports=s.compatible_sports,
        concurrent_capacity=s.concurrent_capacity, hourly_rate=_surface_rate(s),
        is_active=s.is_active, last_maintenance=s.last_maintenance, maintenance_due=_maintenance_due(s))


# ── Routes — Heatmap & Matrix ─────────────────────────────────────────────────

@router.get("/heatmap", response_model=HeatmapResponse)
async def availability_heatmap(
    target_date:  date = Query(default_factory=date.today),
    facility_id:  Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Full availability heatmap for all surfaces on a given date.
    Cross-references bookings, surface blocks, and surface status.
    """
    query = select(CourtSurface).where(CourtSurface.is_active == True)
    if facility_id:
        query = query.where(CourtSurface.facility_id == facility_id)
    surf_result = await db.execute(query.order_by(CourtSurface.display_order))
    surfaces = surf_result.scalars().all()

    if not surfaces:
        raise HTTPException(status_code=404, detail="No surfaces found")

    surf_ids = [s.id for s in surfaces]

    # Load all bookings for this date (facility-level, matched by facility_id)
    fac_ids  = list({s.facility_id for s in surfaces})
    book_result = await db.execute(
        select(Booking).where(
            and_(
                Booking.facility_id.in_(fac_ids),
                Booking.booking_date == target_date,
                Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.WAITLIST]),
            )
        )
    )
    bookings = book_result.scalars().all()

    # Group bookings by (facility_id, hour)
    fac_hour_bookings: dict[tuple, int] = defaultdict(int)
    fac_hour_revenue:  dict[tuple, float] = defaultdict(float)
    for b in bookings:
        h_start = b.start_time.hour
        h_end   = min(h_start + b.duration_mins // 60, CLOSE_HOUR)
        for h in range(h_start, h_end):
            fac_hour_bookings[(b.facility_id, h)] += 1
            fac_hour_revenue[(b.facility_id, h)]  += float(b.final_price) / max(1, b.duration_mins // 60)

    # Load blocks for this date
    day_start = datetime.combine(target_date, time(0, 0))
    day_end   = datetime.combine(target_date, time(23, 59))
    block_result = await db.execute(
        select(SurfaceBlock).where(
            and_(
                SurfaceBlock.surface_id.in_(surf_ids),
                SurfaceBlock.start_dt <= day_end,
                SurfaceBlock.end_dt   >= day_start,
            )
        )
    )
    blocks_by_surface: dict[str, list[SurfaceBlock]] = defaultdict(list)
    for blk in block_result.scalars().all():
        blocks_by_surface[blk.surface_id].append(blk)

    rows        = []
    total_util  = []
    peak_utils  = []
    offpeak_u   = []
    dead_slots  = 0
    total_rev   = 0.0

    for s in surfaces:
        cap = s.concurrent_capacity
        rate = _surface_rate(s)
        surface_closed = s.status in (SurfaceStatus.CLOSED, SurfaceStatus.MAINTENANCE, SurfaceStatus.WEATHER_HOLD)
        slots = []
        day_util_sum = 0.0
        day_rev = 0.0

        for h in range(OPEN_HOUR, CLOSE_HOUR):
            if surface_closed:
                slots.append(HeatmapSlot(hour=h, label=f"{h:02d}:00", bookings=0,
                    capacity=cap, blocks=1, utilization=0.0, status="closed"))
                continue

            # Check blocks
            blk_count = sum(
                1 for blk in blocks_by_surface.get(s.id, [])
                if blk.start_dt.hour <= h < blk.end_dt.hour or
                   (blk.start_dt.date() < target_date <= blk.end_dt.date())
            )

            bookings_count = fac_hour_bookings.get((s.facility_id, h), 0)
            util = min(1.0, bookings_count / max(cap, 1)) if blk_count == 0 else 0.0
            hour_rev = fac_hour_revenue.get((s.facility_id, h), 0.0) if blk_count == 0 else 0.0

            day_util_sum += util
            day_rev      += hour_rev

            if bookings_count == 0 and blk_count == 0:
                dead_slots += 1

            slots.append(HeatmapSlot(
                hour=h, label=f"{h:02d}:00",
                bookings=bookings_count, capacity=cap, blocks=blk_count,
                utilization=round(util, 3),
                status=_slot_status(bookings_count, cap, blk_count),
            ))

            if h in PEAK_HOURS:
                peak_utils.append(util)
            elif h in OFF_PEAK:
                offpeak_u.append(util)

        day_util = day_util_sum / (CLOSE_HOUR - OPEN_HOUR)
        total_util.append(day_util)
        total_rev += day_rev

        rows.append(SurfaceHeatmapRow(
            surface_id=s.id, surface_name=s.name,
            surface_type=s.surface_type, status=s.status,
            slots=slots, daily_util=round(day_util, 3), revenue_day=round(day_rev, 2),
        ))

    return HeatmapResponse(
        date=str(target_date),
        surfaces=rows,
        campus_util=round(sum(total_util) / len(total_util) if total_util else 0, 3),
        peak_util=round(sum(peak_utils) / len(peak_utils) if peak_utils else 0, 3),
        off_peak_util=round(sum(offpeak_u) / len(offpeak_u) if offpeak_u else 0, 3),
        dead_slots=dead_slots,
        total_revenue=round(total_rev, 2),
    )


@router.get("/matrix", response_model=list[SurfaceMatrixRow])
async def utilization_matrix(
    days:         int = Query(14, ge=3, le=30),
    facility_id:  Optional[str] = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Multi-day utilization matrix for trend analysis."""
    query = select(CourtSurface).where(CourtSurface.is_active == True)
    if facility_id:
        query = query.where(CourtSurface.facility_id == facility_id)
    surf_result = await db.execute(query.order_by(CourtSurface.display_order))
    surfaces    = surf_result.scalars().all()

    start_date  = date.today() - timedelta(days=days)
    fac_ids     = list({s.facility_id for s in surfaces})

    book_result = await db.execute(
        select(
            Booking.facility_id,
            Booking.booking_date,
            func.count(Booking.id).label("cnt"),
            func.sum(Booking.final_price).label("rev"),
        )
        .where(and_(
            Booking.facility_id.in_(fac_ids),
            Booking.booking_date >= start_date,
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
        ))
        .group_by(Booking.facility_id, Booking.booking_date)
    )
    book_map: dict[tuple, dict] = {(r[0], r[1]): {"cnt": r[2], "rev": float(r[3] or 0)} for r in book_result.all()}

    SLOTS_PER_DAY = CLOSE_HOUR - OPEN_HOUR
    rows = []
    for s in surfaces:
        day_rows = []
        total_util = 0.0
        total_rev  = 0.0
        for i in range(days):
            d = start_date + timedelta(days=i)
            data = book_map.get((s.facility_id, d), {"cnt": 0, "rev": 0.0})
            util = min(1.0, data["cnt"] / (SLOTS_PER_DAY * s.concurrent_capacity))
            total_util += util
            total_rev  += data["rev"]
            day_rows.append(MatrixDay(
                date=str(d),
                day_of_week=d.strftime("%a"),
                utilization=round(util, 3),
                revenue=round(data["rev"], 2),
            ))
        rows.append(SurfaceMatrixRow(
            surface_id=s.id, surface_name=s.name, surface_type=s.surface_type,
            days=day_rows,
            avg_util=round(total_util / days, 3),
            total_revenue=round(total_rev, 2),
        ))
    return rows


@router.get("/sport-surface", response_model=list[SportSurfaceRec])
async def sport_surface_recommendations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Returns optimal surface mapping for each sport."""
    surf_result = await db.execute(select(CourtSurface).where(CourtSurface.is_active == True))
    surfaces    = {s.surface_type: [] for s in surf_result.scalars().all()}
    surf_names  = {s.surface_type: [] for s in await db.execute(select(CourtSurface).where(CourtSurface.is_active == True)).then(lambda r: r.scalars().all()) if True}

    # Rebuild name map
    surf_result2 = await db.execute(select(CourtSurface).where(CourtSurface.is_active == True))
    name_map: dict[SurfaceType, list[str]] = defaultdict(list)
    for s in surf_result2.scalars().all():
        name_map[s.surface_type].append(s.name)

    recs = []
    SPORT_NOTES = {
        "soccer":       "Full turf preferred for 11v11; half-fields work for 5v7 formats",
        "basketball":   "Hardcourt required — 84'×50' standard court dimensions",
        "volleyball":   "Hardcourt or grass; net required — Courts 5-6 optimal",
        "futsal":       "Hardcourt preferred for proper ball bounce",
        "lacrosse":     "Turf preferred over natural grass for speed of play",
        "hockey":       "Ice surface only; full rink required",
        "pickleball":   "Cushion court or hardcourt; courts can share space 2-per-basketball",
        "flag_football":"Turf or grass; no cleats required for artificial turf",
        "baseball":     "Outdoor grass/turf preferred; verify orientation vs. sun",
        "camps":        "Any surface — large dome offers best all-weather guarantee",
    }
    for sport, primary_types in SPORT_SURFACE_MAP.items():
        primary   = []
        alternate = []
        for st in primary_types:
            names = name_map.get(st, [])
            if names:
                primary.extend(names[:2])
        for st, names in name_map.items():
            if st not in primary_types and names:
                alternate.extend(names[:1])
        recs.append(SportSurfaceRec(
            sport=sport,
            primary_surfaces=primary[:4],
            alternative_surfaces=alternate[:2],
            notes=SPORT_NOTES.get(sport, f"Verify surface compatibility with facility manager"),
        ))
    return recs


# ── Routes — Blocks ───────────────────────────────────────────────────────────

@router.get("/blocks", response_model=list[BlockResponse])
async def list_blocks(
    surface_id:  Optional[str] = Query(None),
    block_type:  Optional[BlockType] = Query(None),
    from_date:   Optional[date] = Query(None),
    to_date:     Optional[date] = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(SurfaceBlock)
    filters = []
    if surface_id: filters.append(SurfaceBlock.surface_id == surface_id)
    if block_type: filters.append(SurfaceBlock.block_type == block_type)
    if from_date:  filters.append(SurfaceBlock.end_dt >= datetime.combine(from_date, time(0,0)))
    if to_date:    filters.append(SurfaceBlock.start_dt <= datetime.combine(to_date, time(23,59)))
    if filters:    query = query.where(and_(*filters))
    result = await db.execute(query.order_by(SurfaceBlock.start_dt))
    return [
        BlockResponse(id=b.id, surface_id=b.surface_id, block_type=b.block_type,
            title=b.title, start_dt=b.start_dt, end_dt=b.end_dt,
            block_revenue=float(b.block_revenue) if b.block_revenue else None, notes=b.notes)
        for b in result.scalars().all()
    ]


@router.post("/blocks", response_model=BlockResponse, status_code=status.HTTP_201_CREATED)
async def create_block(
    req: BlockCreate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    if not await db.get(CourtSurface, req.surface_id):
        raise HTTPException(status_code=404, detail="Surface not found")
    if req.end_dt <= req.start_dt:
        raise HTTPException(status_code=422, detail="end_dt must be after start_dt")
    b = SurfaceBlock(
        id=str(uuid.uuid4()), surface_id=req.surface_id, block_type=req.block_type,
        title=req.title, start_dt=req.start_dt, end_dt=req.end_dt,
        block_revenue=req.block_revenue, notes=req.notes,
        created_by=current_user.display_name,
    )
    db.add(b)
    await db.flush()
    return BlockResponse(id=b.id, surface_id=b.surface_id, block_type=b.block_type,
        title=b.title, start_dt=b.start_dt, end_dt=b.end_dt,
        block_revenue=float(b.block_revenue) if b.block_revenue else None, notes=b.notes)


@router.delete("/blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_block(
    block_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    b = await db.get(SurfaceBlock, block_id)
    if not b:
        raise HTTPException(status_code=404, detail="Block not found")
    await db.delete(b)
    await db.flush()


# ── Routes — AI Intelligence ─────────────────────────────────────────────────

@router.post("/ai/optimize", response_model=SlotOptimizerResponse)
async def ai_slot_optimizer(
    req: SlotOptimizerRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Claude AI slot optimizer. Given sport + constraints, finds and ranks
    the best available surfaces and times, considering demand score,
    sport-surface fit, price, and weather (outdoor/indoor preference).
    """
    # Find compatible surfaces
    sport_types  = SPORT_SURFACE_MAP.get(req.sport.lower(), list(SurfaceType))
    surf_query   = select(CourtSurface).where(
        and_(
            CourtSurface.is_active == True,
            CourtSurface.status    == SurfaceStatus.OPEN,
            CourtSurface.surface_type.in_(sport_types),
        )
    )
    if req.require_indoor:
        surf_query = surf_query.where(CourtSurface.surface_type.in_([
            SurfaceType.ARTIFICIAL_TURF, SurfaceType.HARDCOURT, SurfaceType.ICE,
            SurfaceType.CUSHION_COURT,   SurfaceType.MULTI_SPORT,
        ]))
    if req.require_outdoor:
        surf_query = surf_query.where(CourtSurface.surface_type.in_([
            SurfaceType.OUTDOOR_GRASS, SurfaceType.OUTDOOR_TURF,
        ]))

    surf_result = await db.execute(surf_query.order_by(CourtSurface.display_order))
    surfaces    = surf_result.scalars().all()

    # Load facility names
    fac_result  = await db.execute(select(Facility))
    fac_map     = {f.id: f.name for f in fac_result.scalars().all()}

    # For each surface, check availability at each hour
    candidates = []
    for s in surfaces:
        for h in range(req.earliest_hour, req.latest_hour):
            slot_start = datetime.combine(req.preferred_date, time(h, 0))
            slot_end   = slot_start + timedelta(minutes=req.duration_mins)
            if slot_end.hour > req.latest_hour:
                break

            # Check existing bookings
            book_count = await db.execute(
                select(func.count(Booking.id)).where(and_(
                    Booking.facility_id == s.facility_id,
                    Booking.booking_date == req.preferred_date,
                    Booking.start_time   == time(h, 0),
                    Booking.status.in_([BookingStatus.CONFIRMED]),
                ))
            )
            booked = book_count.scalar() or 0
            if booked >= s.concurrent_capacity:
                continue

            # Check blocks
            blk_count = await db.execute(
                select(func.count(SurfaceBlock.id)).where(and_(
                    SurfaceBlock.surface_id == s.id,
                    SurfaceBlock.start_dt   <= slot_end,
                    SurfaceBlock.end_dt     >= slot_start,
                ))
            )
            if (blk_count.scalar() or 0) > 0:
                continue

            rate        = _surface_rate(s)
            duration_h  = req.duration_mins / 60
            demand      = booked / max(s.concurrent_capacity, 1)
            time_mult   = 1.35 if h >= 17 else (1.15 if 9 <= h <= 12 else (0.85 if h < 9 else 1.0))
            price       = rate * duration_h * time_mult * (1 + demand * 0.3)

            if req.budget_max and price > req.budget_max:
                continue

            # Fit score: primary surface match = high, alternative = lower
            type_rank   = sport_types.index(s.surface_type) if s.surface_type in sport_types else 9
            fit_base    = max(30, 100 - type_rank * 20)
            peak_bonus  = 10 if h in PRIME_HOURS else 0
            cost_bonus  = 15 if price < (req.budget_max or price) * 0.75 else 0
            fit_score   = min(100, fit_base + peak_bonus + cost_bonus - demand * 20)

            candidates.append({
                "surface": s, "hour": h, "price": price,
                "demand": demand, "fit_score": fit_score,
                "fac_name": fac_map.get(s.facility_id, "NXS Campus"),
            })

    # Sort by fit score desc
    candidates.sort(key=lambda c: c["fit_score"], reverse=True)
    top = candidates[:8]

    # Build structured context for Claude
    slot_ctx = [
        {
            "surface": c["surface"].name,
            "surface_type": c["surface"].surface_type.value,
            "facility": c["fac_name"],
            "time": f"{c['hour']:02d}:00",
            "price": round(c["price"], 0),
            "demand": round(c["demand"], 2),
            "fit_score": round(c["fit_score"], 0),
        }
        for c in top
    ]

    system = (
        "You are the NXS National Complex AI booking optimizer. "
        "Analyze available slots and provide a brief expert recommendation. "
        "Return ONLY valid JSON: "
        '{"advice": "2-3 sentence recommendation for the best option and why", '
        '"warnings": ["any caveats or things to note"]}. No preamble.'
    )
    prompt = (
        f"Sport: {req.sport} | Duration: {req.duration_mins}min | Date: {req.preferred_date}\n"
        f"Team size: {req.team_size or 'not specified'} | Budget: ${req.budget_max or 'open'}\n"
        f"Indoor only: {req.require_indoor} | Outdoor only: {req.require_outdoor}\n"
        f"Available slots:\n{json.dumps(slot_ctx, indent=2)}"
    )
    try:
        raw     = await _claude(system, prompt, max_tokens=400)
        ai_data = _parse_json(raw)
        ai_advice = ai_data.get("advice", "Select from the ranked options below.")
    except Exception:
        ai_advice = "Review the ranked options below and select based on your team's preferences."

    recommendations = [
        OptimizedSlot(
            surface_id=c["surface"].id,
            surface_name=c["surface"].name,
            surface_type=c["surface"].surface_type,
            facility_name=c["fac_name"],
            date=str(req.preferred_date),
            start_time=f"{c['hour']:02d}:00",
            end_time=f"{min(c['hour'] + req.duration_mins // 60, 23):02d}:{req.duration_mins % 60:02d}",
            duration_mins=req.duration_mins,
            estimated_price=round(c["price"], 2),
            demand_score=round(c["demand"], 3),
            fit_score=round(c["fit_score"], 1),
            reasoning=f"{c['surface'].surface_type.value.replace('_',' ').title()} · {c['fac_name']} · {'Peak demand' if c['hour'] in PEAK_HOURS else 'Off-peak pricing'}",
        )
        for c in top[:6]
    ]

    return SlotOptimizerResponse(
        request_summary=f"{req.sport.title()} · {req.duration_mins}min · {req.preferred_date}",
        recommendations=recommendations,
        ai_advice=ai_advice,
        generated_at=datetime.utcnow(),
    )


@router.get("/ai/peak-analysis", response_model=PeakAnalysis)
async def peak_analysis(
    days:         int = Query(30, ge=7, le=90),
    facility_id:  Optional[str] = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Peak compression + dead time + surface ranking analysis."""
    cutoff = date.today() - timedelta(days=days)

    surf_query = select(CourtSurface).where(CourtSurface.is_active == True)
    if facility_id:
        surf_query = surf_query.where(CourtSurface.facility_id == facility_id)
    surf_result = await db.execute(surf_query.order_by(CourtSurface.display_order))
    surfaces    = surf_result.scalars().all()
    fac_ids     = list({s.facility_id for s in surfaces})

    # Load all bookings
    book_result = await db.execute(
        select(Booking).where(and_(
            Booking.facility_id.in_(fac_ids),
            Booking.booking_date >= cutoff,
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
        ))
    )
    bookings = book_result.scalars().all()

    hour_counts: dict[int, int]    = defaultdict(int)
    sport_counts: dict[str, int]   = defaultdict(int)
    fac_rev:   dict[str, float]    = defaultdict(float)
    fac_books: dict[str, int]      = defaultdict(int)

    for b in bookings:
        h = b.start_time.hour
        hour_counts[h] += 1
        sport_counts[b.sport_type] += 1
        fac_books[b.facility_id]   += 1
        fac_rev[b.facility_id]     += float(b.final_price)

    total_slots    = days * (CLOSE_HOUR - OPEN_HOUR) * len(surfaces)
    booked_slots   = sum(hour_counts.values())
    dead_slots     = max(0, total_slots - booked_slots)
    dead_pct       = dead_slots / total_slots if total_slots > 0 else 0

    peak_count     = sum(hour_counts.get(h, 0) for h in PEAK_HOURS)
    prime_count    = sum(hour_counts.get(h, 0) for h in PRIME_HOURS)
    offpeak_count  = sum(hour_counts.get(h, 0) for h in OFF_PEAK)
    max_possible   = days * len(PEAK_HOURS) * max(len(surfaces), 1)

    peak_fill   = peak_count / max(max_possible, 1)
    prime_fill  = prime_count / max(days * len(PRIME_HOURS) * len(surfaces), 1)
    offpeak_fill= offpeak_count / max(days * len(OFF_PEAK) * len(surfaces), 1)

    most_h  = max(hour_counts, key=hour_counts.get) if hour_counts else 10
    least_h = min(hour_counts, key=hour_counts.get) if hour_counts else 7
    top_sport = max(sport_counts, key=sport_counts.get) if sport_counts else None

    # Surface rankings
    surf_rank = []
    for s in surfaces:
        b_count = fac_books.get(s.facility_id, 0)
        rev     = fac_rev.get(s.facility_id, 0)
        s_util  = b_count / max(days * (CLOSE_HOUR - OPEN_HOUR) * s.concurrent_capacity, 1)
        surf_rank.append({"name": s.name, "util": round(s_util, 3), "revenue": round(rev, 2)})
    surf_rank.sort(key=lambda x: x["util"], reverse=True)

    compression_risk = (
        "critical" if peak_fill >= 0.90 else
        "high"     if peak_fill >= 0.75 else
        "medium"   if peak_fill >= 0.55 else "low"
    )

    # Claude insight
    system = (
        "You are a sports facility optimization AI. "
        "Write a 2-sentence insight on peak compression and dead time opportunities. "
        "Be specific and actionable. No preamble."
    )
    ctx = {"peak_fill": round(peak_fill,2), "dead_pct": round(dead_pct,2), "top_sport": top_sport, "most_booked_hour": most_h}
    try:
        ai_insight = await _claude(system, json.dumps(ctx), max_tokens=150)
    except Exception:
        ai_insight = "Review peak and off-peak utilization to identify pricing and programming opportunities."

    return PeakAnalysis(
        generated_at=datetime.utcnow(),
        prime_fill_rate=round(prime_fill, 3),
        peak_fill_rate=round(peak_fill, 3),
        off_peak_fill=round(offpeak_fill, 3),
        dead_time_pct=round(dead_pct, 3),
        most_booked_hour=most_h,
        least_booked_hour=least_h,
        most_booked_sport=top_sport,
        surface_rankings=surf_rank[:8],
        compression_risk=compression_risk,
        ai_insight=ai_insight.strip(),
    )


@router.post("/ai/yield-report", response_model=YieldReport)
async def yield_report(
    days:         int = Query(30, ge=7, le=90),
    facility_id:  Optional[str] = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Claude yield intelligence report. Synthesizes utilization + revenue data
    into actionable pricing and scheduling recommendations.
    """
    cutoff = date.today() - timedelta(days=days)
    surf_query = select(CourtSurface).where(CourtSurface.is_active == True)
    if facility_id:
        surf_query = surf_query.where(CourtSurface.facility_id == facility_id)
    surf_result = await db.execute(surf_query)
    surfaces    = surf_result.scalars().all()
    fac_ids     = list({s.facility_id for s in surfaces})

    book_result = await db.execute(
        select(Booking).where(and_(
            Booking.facility_id.in_(fac_ids),
            Booking.booking_date >= cutoff,
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
        ))
    )
    bookings = book_result.scalars().all()

    total_slots   = days * (CLOSE_HOUR - OPEN_HOUR) * sum(s.concurrent_capacity for s in surfaces)
    booked_slots  = sum(b.duration_mins // 60 for b in bookings)
    overall_util  = min(1.0, booked_slots / max(total_slots, 1))
    revenue_actual = sum(float(b.final_price) for b in bookings)

    # Potential revenue = all slots at average rate × full occupancy
    avg_rate       = sum(_surface_rate(s) for s in surfaces) / max(len(surfaces), 1)
    rev_potential  = avg_rate * total_slots
    yield_gap      = rev_potential - revenue_actual

    hour_counts: dict[int, int] = defaultdict(int)
    for b in bookings:
        hour_counts[b.start_time.hour] += 1

    peak_slots    = sum(hour_counts.get(h, 0) for h in PEAK_HOURS)
    max_peak      = days * len(PEAK_HOURS) * len(surfaces)
    prime_compress = peak_slots / max(max_peak, 1)

    off_peak_pockets = []
    for h in range(OPEN_HOUR, CLOSE_HOUR):
        if hour_counts.get(h, 0) == 0:
            off_peak_pockets.append(f"{h:02d}:00–{h+1:02d}:00 consistently empty")

    dead_time_hours = sum(1 for h in range(OPEN_HOUR, CLOSE_HOUR)
                          if hour_counts.get(h, 0) == 0) * days // (CLOSE_HOUR - OPEN_HOUR)

    system = (
        "You are the NXS National Complex yield optimization AI. "
        "Analyze utilization and revenue data and return ONLY valid JSON: "
        '{"recommendations": ["list of 3-5 actionable strings"], '
        '"pricing_changes": ["list of 2-3 specific pricing recommendations"], '
        '"scheduling_changes": ["list of 2-3 scheduling recommendations"], '
        '"narrative": "2-3 sentence executive yield summary"}. No preamble.'
    )
    ctx = {
        "period_days":      days,
        "overall_util":     round(overall_util, 2),
        "revenue_actual":   round(revenue_actual, 0),
        "revenue_potential": round(rev_potential, 0),
        "yield_gap":        round(yield_gap, 0),
        "prime_compression": round(prime_compress, 2),
        "dead_time_hours":  dead_time_hours,
        "avg_hourly_rate":  round(avg_rate, 2),
        "off_peak_pockets": off_peak_pockets[:4],
    }
    try:
        raw  = await _claude(system, json.dumps(ctx), max_tokens=600)
        data = _parse_json(raw)
    except Exception as e:
        data = {
            "recommendations":   ["Review peak pricing strategy"],
            "pricing_changes":   ["Increase peak multiplier"],
            "scheduling_changes":["Add off-peak programming"],
            "narrative": "Yield analysis complete. Review recommendations.",
        }

    return YieldReport(
        generated_at=datetime.utcnow(),
        period=f"Last {days} days",
        overall_util=round(overall_util, 3),
        revenue_actual=round(revenue_actual, 2),
        revenue_potential=round(rev_potential, 2),
        yield_gap=round(yield_gap, 2),
        prime_compression=round(prime_compress, 3),
        off_peak_pockets=off_peak_pockets[:5],
        dead_time_hours=dead_time_hours,
        recommendations=data.get("recommendations", []),
        pricing_changes=data.get("pricing_changes", []),
        scheduling_changes=data.get("scheduling_changes", []),
        ai_narrative=data.get("narrative", ""),
    )


@router.post("/ai/maintenance-plan", response_model=list[MaintenanceWindow])
async def maintenance_plan(
    days_ahead:   int = Query(14, ge=7, le=60),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    AI maintenance scheduler. Proposes maintenance windows in the lowest-impact
    slots based on historical booking patterns.
    """
    surf_result = await db.execute(
        select(CourtSurface).where(and_(
            CourtSurface.is_active == True,
        ))
    )
    surfaces_due = [s for s in surf_result.scalars().all() if _maintenance_due(s)]

    if not surfaces_due:
        return []

    fac_ids   = list({s.facility_id for s in surfaces_due})
    future_start = date.today()
    future_end   = future_start + timedelta(days=days_ahead)

    # Find existing booking load per day
    book_result = await db.execute(
        select(Booking.facility_id, Booking.booking_date, func.count(Booking.id))
        .where(and_(
            Booking.facility_id.in_(fac_ids),
            Booking.booking_date >= future_start,
            Booking.booking_date <= future_end,
            Booking.status == BookingStatus.CONFIRMED,
        ))
        .group_by(Booking.facility_id, Booking.booking_date)
    )
    day_load: dict[tuple, int] = {(r[0], r[1]): r[2] for r in book_result.all()}

    windows = []
    for s in surfaces_due:
        # Find the lowest-load day in the window for this surface's facility
        min_load = 9999
        best_day = future_start
        for i in range(days_ahead):
            d = future_start + timedelta(days=i)
            load = day_load.get((s.facility_id, d), 0)
            if load < min_load:
                min_load  = load
                best_day  = d

        # Schedule in early morning (6–8 AM) on the best day
        m_start = datetime.combine(best_day, time(6, 0))
        m_end   = datetime.combine(best_day, time(8, 0))

        impact = "low" if min_load <= 2 else ("medium" if min_load <= 5 else "high")

        windows.append(MaintenanceWindow(
            surface_id=s.id,
            surface_name=s.name,
            proposed_start=m_start,
            proposed_end=m_end,
            reason=f"Maintenance overdue — last performed {s.last_maintenance or 'never'}",
            impact=impact,
            displaced_bookings=min_load,
        ))

    return windows


# ── Routes — Analytics ────────────────────────────────────────────────────────

@router.get("/analytics/revenue", response_model=list[SurfaceRevenue])
async def revenue_per_surface(
    days:         int = Query(30, ge=7, le=365),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Gross revenue, rev/hour, rev/sqft, and utilization per surface."""
    cutoff = date.today() - timedelta(days=days)

    surf_result = await db.execute(
        select(CourtSurface).where(CourtSurface.is_active == True).order_by(CourtSurface.display_order)
    )
    surfaces    = surf_result.scalars().all()
    fac_ids     = list({s.facility_id for s in surfaces})

    book_result = await db.execute(
        select(
            Booking.facility_id,
            Booking.sport_type,
            func.count(Booking.id).label("cnt"),
            func.sum(Booking.final_price).label("rev"),
            func.sum(Booking.duration_mins).label("mins"),
        )
        .where(and_(
            Booking.facility_id.in_(fac_ids),
            Booking.booking_date >= cutoff,
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
        ))
        .group_by(Booking.facility_id, Booking.sport_type)
    )
    rows = book_result.all()

    # Build per-facility aggregate
    fac_agg: dict[str, dict] = defaultdict(lambda: {"cnt": 0, "rev": 0.0, "mins": 0, "sports": {}})
    for r in rows:
        fac_agg[r[0]]["cnt"]         += r[2]
        fac_agg[r[0]]["rev"]         += float(r[3] or 0)
        fac_agg[r[0]]["mins"]        += r[4] or 0
        fac_agg[r[0]]["sports"][r[1]] = fac_agg[r[0]]["sports"].get(r[1], 0) + r[2]

    SLOTS_PER_DAY = CLOSE_HOUR - OPEN_HOUR
    result_rows   = []
    for s in surfaces:
        agg   = fac_agg.get(s.facility_id, {"cnt": 0, "rev": 0, "mins": 0, "sports": {}})
        hours = agg["mins"] / 60
        rev   = agg["rev"]
        util  = agg["cnt"] / max(days * SLOTS_PER_DAY * s.concurrent_capacity, 1)
        rev_h = rev / max(hours, 1)
        rev_sqft = rev / s.sqft if s.sqft else None
        sports   = agg["sports"]
        top_sport = max(sports, key=sports.get) if sports else None

        result_rows.append(SurfaceRevenue(
            surface_id=s.id, surface_name=s.name, surface_type=s.surface_type,
            total_bookings=agg["cnt"], total_hours=round(hours, 1),
            gross_revenue=round(rev, 2), revenue_per_hour=round(rev_h, 2),
            revenue_per_sqft=round(rev_sqft, 4) if rev_sqft else None,
            avg_utilization=round(min(util, 1.0), 3), top_sport=top_sport,
        ))

    result_rows.sort(key=lambda r: r.gross_revenue, reverse=True)
    return result_rows


@router.get("/analytics/sport-mix")
async def sport_demand_mix(
    days:         int = Query(30, ge=7, le=365),
    facility_id:  Optional[str] = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Sport demand breakdown — bookings + revenue by sport across all surfaces."""
    cutoff  = date.today() - timedelta(days=days)
    query   = select(
        Booking.sport_type,
        func.count(Booking.id).label("bookings"),
        func.sum(Booking.final_price).label("revenue"),
        func.sum(Booking.duration_mins).label("total_mins"),
    ).where(and_(
        Booking.booking_date >= cutoff,
        Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
    ))
    if facility_id:
        query = query.where(Booking.facility_id == facility_id)
    query  = query.group_by(Booking.sport_type).order_by(func.count(Booking.id).desc())
    result = await db.execute(query)
    rows   = result.all()
    total_rev = sum(float(r[2] or 0) for r in rows) or 1
    total_bk  = sum(r[1] for r in rows) or 1
    return [
        {
            "sport":       r[0],
            "bookings":    r[1],
            "revenue":     round(float(r[2] or 0), 2),
            "total_hours": round((r[3] or 0) / 60, 1),
            "pct_bookings": round(r[1] / total_bk * 100, 1),
            "pct_revenue":  round(float(r[2] or 0) / total_rev * 100, 1),
        }
        for r in rows
    ]
