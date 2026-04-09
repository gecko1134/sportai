"""
Grants router — grant pipeline, AI match scoring, deadline tracking.

Endpoints:
  GET    /api/grants/           → list grants (staff+)
  POST   /api/grants/           → create grant (staff+)
  GET    /api/grants/pipeline   → active pipeline by status (staff+)
  GET    /api/grants/stats      → awarded total, win rate, pipeline value (staff+)
  GET    /api/grants/{id}       → single grant
  PATCH  /api/grants/{id}       → update status/notes (staff+)
  DELETE /api/grants/{id}       → remove (admin)
  POST   /api/grants/{id}/advance → advance to next pipeline stage (staff+)
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from pydantic import BaseModel, Field
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional
import uuid

from core.database import get_db
from core.auth import require_role
from models.user import User, UserRole
from models.domain import Grant, GrantStatus

router = APIRouter()

# Pipeline stage progression
STAGE_PROGRESSION = {
    GrantStatus.IDENTIFIED:   GrantStatus.DRAFTING,
    GrantStatus.DRAFTING:     GrantStatus.SUBMITTED,
    GrantStatus.SUBMITTED:    GrantStatus.UNDER_REVIEW,
    GrantStatus.UNDER_REVIEW: GrantStatus.AWARDED,
}

# Probability weights by status — used for pipeline value calc
STATUS_PROBABILITY = {
    GrantStatus.IDENTIFIED:   0.15,
    GrantStatus.DRAFTING:     0.25,
    GrantStatus.SUBMITTED:    0.45,
    GrantStatus.UNDER_REVIEW: 0.65,
    GrantStatus.AWARDED:      1.00,
    GrantStatus.DECLINED:     0.00,
    GrantStatus.RENEWED:      0.90,
}


# ── Schemas ───────────────────────────────────────────────────────────────────

class GrantCreate(BaseModel):
    name:               str           = Field(..., min_length=1, max_length=255)
    funder:             str           = Field(..., max_length=255)
    requires_nonprofit: bool          = True
    amount_requested:   Optional[Decimal] = None
    deadline:           Optional[date]    = None
    notes:              Optional[str]     = None


class GrantUpdate(BaseModel):
    name:               Optional[str]         = None
    funder:             Optional[str]         = None
    requires_nonprofit: Optional[bool]        = None
    amount_requested:   Optional[Decimal]     = None
    amount_awarded:     Optional[Decimal]     = None
    deadline:           Optional[date]        = None
    status:             Optional[GrantStatus] = None
    ai_match_score:     Optional[float]       = None
    notes:              Optional[str]         = None


class GrantResponse(BaseModel):
    id:                 str
    name:               str
    funder:             str
    requires_nonprofit: bool
    amount_requested:   Optional[float]
    amount_awarded:     Optional[float]
    deadline:           Optional[date]
    days_to_deadline:   Optional[int]
    status:             GrantStatus
    ai_match_score:     Optional[float]
    weighted_value:     Optional[float]   # amount_requested * probability
    notes:              Optional[str]

    model_config = {"from_attributes": True}


class GrantStats(BaseModel):
    total_grants:          int
    awarded_count:         int
    declined_count:        int
    in_pipeline:           int
    total_awarded:         float
    total_requested:       float
    win_rate:              Optional[float]
    weighted_pipeline_value: float
    expiring_30d:          int   # deadlines in next 30 days


class PipelineView(BaseModel):
    status:    str
    count:     int
    total_value: float
    grants:    list[GrantResponse]


# ── Helper ────────────────────────────────────────────────────────────────────

def _days_to_deadline(deadline: Optional[date]) -> Optional[int]:
    if deadline is None:
        return None
    return (deadline - date.today()).days


def _to_response(g: Grant) -> GrantResponse:
    requested = float(g.amount_requested) if g.amount_requested else None
    prob = STATUS_PROBABILITY.get(g.status, 0.0)
    weighted = round(requested * prob, 2) if requested else None
    return GrantResponse(
        id=g.id,
        name=g.name,
        funder=g.funder,
        requires_nonprofit=g.requires_nonprofit,
        amount_requested=requested,
        amount_awarded=float(g.amount_awarded) if g.amount_awarded else None,
        deadline=g.deadline,
        days_to_deadline=_days_to_deadline(g.deadline),
        status=g.status,
        ai_match_score=float(g.ai_match_score) if g.ai_match_score else None,
        weighted_value=weighted,
        notes=g.notes,
    )


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/stats", response_model=GrantStats)
async def grant_stats(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Grant))
    grants = result.scalars().all()

    awarded = [g for g in grants if g.status == GrantStatus.AWARDED]
    declined = [g for g in grants if g.status == GrantStatus.DECLINED]
    pipeline = [g for g in grants if g.status not in (GrantStatus.AWARDED, GrantStatus.DECLINED)]
    decided = len(awarded) + len(declined)
    win_rate = len(awarded) / decided if decided > 0 else None

    total_awarded = sum(float(g.amount_awarded or 0) for g in awarded)
    total_requested = sum(float(g.amount_requested or 0) for g in grants)
    weighted = sum(
        float(g.amount_requested or 0) * STATUS_PROBABILITY.get(g.status, 0)
        for g in grants
    )

    today = date.today()
    expiring = sum(
        1 for g in pipeline
        if g.deadline and 0 <= (g.deadline - today).days <= 30
    )

    return GrantStats(
        total_grants=len(grants),
        awarded_count=len(awarded),
        declined_count=len(declined),
        in_pipeline=len(pipeline),
        total_awarded=round(total_awarded, 2),
        total_requested=round(total_requested, 2),
        win_rate=round(win_rate, 3) if win_rate is not None else None,
        weighted_pipeline_value=round(weighted, 2),
        expiring_30d=expiring,
    )


@router.get("/pipeline", response_model=list[PipelineView])
async def grant_pipeline(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Kanban-style pipeline grouped by status."""
    result = await db.execute(
        select(Grant)
        .where(Grant.status.notin_([GrantStatus.AWARDED, GrantStatus.DECLINED]))
        .order_by(Grant.deadline.asc().nullslast())
    )
    grants = result.scalars().all()

    stages: dict[str, list] = {s.value: [] for s in GrantStatus}
    for g in grants:
        stages[g.status.value].append(_to_response(g))

    return [
        PipelineView(
            status=s,
            count=len(items),
            total_value=sum(g.amount_requested or 0 for g in items),
            grants=items,
        )
        for s, items in stages.items()
        if items
    ]


@router.get("/", response_model=list[GrantResponse])
async def list_grants(
    status:    Optional[GrantStatus] = Query(None),
    skip:      int                   = Query(0, ge=0),
    limit:     int                   = Query(50, ge=1, le=200),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(Grant)
    if status:
        query = query.where(Grant.status == status)
    query = query.order_by(Grant.deadline.asc().nullslast()).offset(skip).limit(limit)
    result = await db.execute(query)
    return [_to_response(g) for g in result.scalars().all()]


@router.post("/", response_model=GrantResponse, status_code=status.HTTP_201_CREATED)
async def create_grant(
    req: GrantCreate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    grant = Grant(
        id=str(uuid.uuid4()),
        name=req.name,
        funder=req.funder,
        requires_nonprofit=req.requires_nonprofit,
        amount_requested=req.amount_requested,
        deadline=req.deadline,
        status=GrantStatus.IDENTIFIED,
        notes=req.notes,
    )
    db.add(grant)
    await db.flush()
    return _to_response(grant)


@router.get("/{grant_id}", response_model=GrantResponse)
async def get_grant(
    grant_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    grant = await db.get(Grant, grant_id)
    if not grant:
        raise HTTPException(status_code=404, detail="Grant not found")
    return _to_response(grant)


@router.patch("/{grant_id}", response_model=GrantResponse)
async def update_grant(
    grant_id: str,
    req: GrantUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    grant = await db.get(Grant, grant_id)
    if not grant:
        raise HTTPException(status_code=404, detail="Grant not found")
    for field, value in req.model_dump(exclude_none=True).items():
        setattr(grant, field, value)
    await db.flush()
    return _to_response(grant)


@router.post("/{grant_id}/advance", response_model=GrantResponse)
async def advance_grant(
    grant_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Advance grant to the next pipeline stage."""
    grant = await db.get(Grant, grant_id)
    if not grant:
        raise HTTPException(status_code=404, detail="Grant not found")
    next_stage = STAGE_PROGRESSION.get(grant.status)
    if not next_stage:
        raise HTTPException(
            status_code=422,
            detail=f"Grant in '{grant.status.value}' cannot be advanced further via this endpoint"
        )
    grant.status = next_stage
    await db.flush()
    return _to_response(grant)


@router.delete("/{grant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_grant(
    grant_id: str,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    grant = await db.get(Grant, grant_id)
    if not grant:
        raise HTTPException(status_code=404, detail="Grant not found")
    await db.delete(grant)
    await db.flush()
