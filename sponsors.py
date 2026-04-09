"""
Sponsors router — sponsorship pipeline, MVE tracking, renewal risk.

Endpoints:
  GET    /api/sponsors/             → list all sponsors (staff+)
  POST   /api/sponsors/             → create sponsor (admin)
  GET    /api/sponsors/pipeline     → renewal pipeline + risk dashboard (staff+)
  GET    /api/sponsors/stats        → tier ARR, total sponsorship revenue (staff+)
  GET    /api/sponsors/{id}         → single sponsor (staff+)
  PATCH  /api/sponsors/{id}         → update sponsor (admin)
  DELETE /api/sponsors/{id}         → deactivate (admin)
  POST   /api/sponsors/{id}/impressions → log impressions for MVE calc (staff+)
  GET    /api/sponsors/{id}/mve     → media value equivalent summary (staff+)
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
from core.auth import require_role
from models.user import User, UserRole
from models.domain import Sponsor, SponsorTier, SPONSOR_RATES

router = APIRouter()

# CPM rate used for MVE calculations
MVE_CPM = 18.50  # $18.50 per 1,000 impressions — sports venue benchmark


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class SponsorCreate(BaseModel):
    company_name:   str            = Field(..., min_length=1, max_length=255)
    contact_name:   Optional[str]  = None
    contact_email:  Optional[str]  = None
    tier:           SponsorTier
    sector:         Optional[str]  = None
    annual_spend:   Decimal        = Field(..., ge=0)
    contract_start: date
    contract_end:   date
    naming_rights:  Optional[str]  = None


class SponsorUpdate(BaseModel):
    contact_name:    Optional[str]        = None
    contact_email:   Optional[str]        = None
    tier:            Optional[SponsorTier] = None
    annual_spend:    Optional[Decimal]    = None
    contract_end:    Optional[date]       = None
    naming_rights:   Optional[str]        = None
    engagement_score: Optional[float]     = None
    renewal_risk:    Optional[float]      = None
    is_active:       Optional[bool]       = None


class SponsorResponse(BaseModel):
    id:               str
    company_name:     str
    contact_name:     Optional[str]
    contact_email:    Optional[str]
    tier:             SponsorTier
    sector:           Optional[str]
    annual_spend:     float
    contract_start:   date
    contract_end:     date
    days_to_renewal:  int
    engagement_score: Optional[float]
    renewal_risk:     Optional[float]
    naming_rights:    Optional[str]
    is_active:        bool

    model_config = {"from_attributes": True}


class ImpressionsLog(BaseModel):
    event_name:      str
    event_date:      date
    attendees:       int
    impressions_per_attendee: float = Field(default=4.2, ge=1.0)
    placement:       str = "main_scoreboard"


class MVESummary(BaseModel):
    sponsor_id:        str
    company_name:      str
    total_impressions: int
    media_value:       float   # MVE in USD
    cpm_rate:          float
    events_counted:    int
    as_of:             datetime


class SponsorStats(BaseModel):
    total_sponsors:      int
    active_sponsors:     int
    total_arr:           float
    tier_arr:            dict
    avg_engagement:      Optional[float]
    high_renewal_risk:   int   # renewal_risk >= 0.60
    contracts_expiring_90d: int


class RenewalPipelineItem(BaseModel):
    id:              str
    company_name:    str
    tier:            SponsorTier
    annual_spend:    float
    contract_end:    date
    days_remaining:  int
    renewal_risk:    Optional[float]
    engagement_score: Optional[float]
    risk_label:      str


# ── Helper ────────────────────────────────────────────────────────────────────

def _days_to_renewal(contract_end: date) -> int:
    return (contract_end - date.today()).days


def _to_response(s: Sponsor) -> SponsorResponse:
    return SponsorResponse(
        id=s.id,
        company_name=s.company_name,
        contact_name=s.contact_name,
        contact_email=s.contact_email,
        tier=s.tier,
        sector=s.sector,
        annual_spend=float(s.annual_spend),
        contract_start=s.contract_start,
        contract_end=s.contract_end,
        days_to_renewal=_days_to_renewal(s.contract_end),
        engagement_score=float(s.engagement_score) if s.engagement_score else None,
        renewal_risk=float(s.renewal_risk) if s.renewal_risk else None,
        naming_rights=s.naming_rights,
        is_active=s.is_active,
    )


# ── In-memory impressions ledger ──────────────────────────────────────────────
# In production: replace with ImpressionLog ORM model + table

_impressions: dict[str, list[dict]] = {}


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/stats", response_model=SponsorStats)
async def sponsor_stats(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """ARR by tier, active count, renewal risk summary."""
    result = await db.execute(select(Sponsor))
    all_sponsors = result.scalars().all()
    active = [s for s in all_sponsors if s.is_active]

    tier_arr: dict = {tier.value: 0.0 for tier in SponsorTier}
    for s in active:
        tier_arr[s.tier.value] += float(s.annual_spend)

    eng_scores = [float(s.engagement_score) for s in active if s.engagement_score is not None]
    avg_eng = sum(eng_scores) / len(eng_scores) if eng_scores else None

    high_risk = sum(1 for s in active if s.renewal_risk and float(s.renewal_risk) >= 0.60)
    expiring = sum(1 for s in active if 0 <= _days_to_renewal(s.contract_end) <= 90)

    return SponsorStats(
        total_sponsors=len(all_sponsors),
        active_sponsors=len(active),
        total_arr=sum(float(s.annual_spend) for s in active),
        tier_arr=tier_arr,
        avg_engagement=round(avg_eng, 3) if avg_eng else None,
        high_renewal_risk=high_risk,
        contracts_expiring_90d=expiring,
    )


@router.get("/pipeline", response_model=list[RenewalPipelineItem])
async def renewal_pipeline(
    days_out: int = Query(180, ge=30, le=365),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Active sponsors with contracts expiring within days_out. Sorted by risk."""
    result = await db.execute(select(Sponsor).where(Sponsor.is_active == True))
    sponsors = result.scalars().all()
    cutoff = date.today()

    pipeline = []
    for s in sponsors:
        days = _days_to_renewal(s.contract_end)
        if days < 0 or days > days_out:
            continue
        risk = float(s.renewal_risk) if s.renewal_risk else None
        if risk is None:
            risk_label = "unknown"
        elif risk >= 0.75:
            risk_label = "critical"
        elif risk >= 0.50:
            risk_label = "high"
        elif risk >= 0.25:
            risk_label = "medium"
        else:
            risk_label = "low"

        pipeline.append(RenewalPipelineItem(
            id=s.id,
            company_name=s.company_name,
            tier=s.tier,
            annual_spend=float(s.annual_spend),
            contract_end=s.contract_end,
            days_remaining=days,
            renewal_risk=risk,
            engagement_score=float(s.engagement_score) if s.engagement_score else None,
            risk_label=risk_label,
        ))

    return sorted(pipeline, key=lambda x: (x.renewal_risk or 0), reverse=True)


@router.get("/", response_model=list[SponsorResponse])
async def list_sponsors(
    tier:      Optional[SponsorTier] = Query(None),
    is_active: Optional[bool]        = Query(True),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(Sponsor)
    filters = []
    if tier is not None:
        filters.append(Sponsor.tier == tier)
    if is_active is not None:
        filters.append(Sponsor.is_active == is_active)
    if filters:
        query = query.where(and_(*filters))
    query = query.order_by(Sponsor.tier, Sponsor.company_name)
    result = await db.execute(query)
    return [_to_response(s) for s in result.scalars().all()]


@router.post("/", response_model=SponsorResponse, status_code=status.HTTP_201_CREATED)
async def create_sponsor(
    req: SponsorCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    if req.contract_end <= req.contract_start:
        raise HTTPException(status_code=422, detail="contract_end must be after contract_start")

    sponsor = Sponsor(
        id=str(uuid.uuid4()),
        company_name=req.company_name,
        contact_name=req.contact_name,
        contact_email=req.contact_email,
        tier=req.tier,
        sector=req.sector,
        annual_spend=req.annual_spend,
        contract_start=req.contract_start,
        contract_end=req.contract_end,
        naming_rights=req.naming_rights,
        is_active=True,
    )
    db.add(sponsor)
    await db.flush()
    return _to_response(sponsor)


@router.get("/{sponsor_id}", response_model=SponsorResponse)
async def get_sponsor(
    sponsor_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    sponsor = await db.get(Sponsor, sponsor_id)
    if not sponsor:
        raise HTTPException(status_code=404, detail="Sponsor not found")
    return _to_response(sponsor)


@router.patch("/{sponsor_id}", response_model=SponsorResponse)
async def update_sponsor(
    sponsor_id: str,
    req: SponsorUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    sponsor = await db.get(Sponsor, sponsor_id)
    if not sponsor:
        raise HTTPException(status_code=404, detail="Sponsor not found")
    for field, value in req.model_dump(exclude_none=True).items():
        setattr(sponsor, field, value)
    await db.flush()
    return _to_response(sponsor)


@router.delete("/{sponsor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_sponsor(
    sponsor_id: str,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    sponsor = await db.get(Sponsor, sponsor_id)
    if not sponsor:
        raise HTTPException(status_code=404, detail="Sponsor not found")
    sponsor.is_active = False
    await db.flush()


@router.post("/{sponsor_id}/impressions", status_code=status.HTTP_201_CREATED)
async def log_impressions(
    sponsor_id: str,
    req: ImpressionsLog,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Log an event's attendee-to-impression conversion for MVE tracking."""
    sponsor = await db.get(Sponsor, sponsor_id)
    if not sponsor:
        raise HTTPException(status_code=404, detail="Sponsor not found")

    total_impressions = int(req.attendees * req.impressions_per_attendee)
    entry = {
        "event_name": req.event_name,
        "event_date": req.event_date.isoformat(),
        "attendees": req.attendees,
        "impressions": total_impressions,
        "placement": req.placement,
        "mve": round(total_impressions / 1000 * MVE_CPM, 2),
    }
    _impressions.setdefault(sponsor_id, []).append(entry)

    return {
        "sponsor_id": sponsor_id,
        "event_name": req.event_name,
        "impressions_logged": total_impressions,
        "mve_usd": entry["mve"],
    }


@router.get("/{sponsor_id}/mve", response_model=MVESummary)
async def get_mve(
    sponsor_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Media Value Equivalent summary for a sponsor. MTD/season rollup."""
    sponsor = await db.get(Sponsor, sponsor_id)
    if not sponsor:
        raise HTTPException(status_code=404, detail="Sponsor not found")

    logs = _impressions.get(sponsor_id, [])
    total_impressions = sum(e["impressions"] for e in logs)
    total_mve = sum(e["mve"] for e in logs)

    return MVESummary(
        sponsor_id=sponsor_id,
        company_name=sponsor.company_name,
        total_impressions=total_impressions,
        media_value=round(total_mve, 2),
        cpm_rate=MVE_CPM,
        events_counted=len(logs),
        as_of=datetime.utcnow(),
    )
