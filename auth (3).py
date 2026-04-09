"""
Board of Directors & Committee AI — NXS National Complex

Governance intelligence layer. Claude synthesizes data from every operational
module to produce board-ready artifacts:

  Director & Committee management
  Meeting lifecycle (schedule → agenda → briefing → minutes → resolutions)
  AI Briefing Package — pulls live data from revenue, grants, membership,
    sponsors, tournaments, weather and assembles a structured director brief
  Agenda generation — contextual, data-driven meeting agendas
  Minutes drafting — formal meeting minutes from agenda + attendee notes
  Resolution drafting — properly formatted board/foundation resolutions
  Executive Report — comprehensive ED report for board consumption
  Governance memo — ad-hoc Claude-drafted governance communications

Two legal entities:
  NXS Development LLC  — for-profit operating company
  NXS Foundation Inc.  — 501(c)(3) nonprofit (grants, community programs)

Endpoints:
  GET  /api/board-ai/summary                  → governance dashboard
  GET  /api/board-ai/directors                → director roster
  POST /api/board-ai/directors                → add director (admin)
  GET  /api/board-ai/committees               → committee list
  POST /api/board-ai/committees               → create committee (admin)
  POST /api/board-ai/committees/{id}/members  → add director to committee

  GET  /api/board-ai/meetings                 → meeting list
  POST /api/board-ai/meetings                 → schedule meeting (admin)
  GET  /api/board-ai/meetings/{id}            → meeting detail
  PATCH /api/board-ai/meetings/{id}           → update meeting
  POST /api/board-ai/meetings/{id}/agenda     → AI-generate agenda
  POST /api/board-ai/meetings/{id}/briefing   → generate full director briefing
  POST /api/board-ai/meetings/{id}/minutes    → AI-draft meeting minutes
  PATCH /api/board-ai/meetings/{id}/complete  → mark complete with outcomes

  GET  /api/board-ai/resolutions              → resolution log
  POST /api/board-ai/resolutions              → create resolution
  POST /api/board-ai/resolutions/draft        → Claude drafts resolution text
  PATCH /api/board-ai/resolutions/{id}/vote   → record vote outcome

  POST /api/board-ai/report/executive         → Claude executive director report
  POST /api/board-ai/memo                     → Claude governance memo
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from pydantic import BaseModel, Field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional
import anthropic
import json
import uuid

from core.database import get_db
from core.auth import require_role
from core.config import settings
from models.user import User, UserRole
from models.domain import (
    Director, DirectorRole, EntityType,
    Committee, CommitteeType, CommitteeMembership,
    BoardMeeting, MeetingType, MeetingStatus,
    Resolution, ResolutionStatus,
    # Operational data for briefings
    Member, MembershipTier, MEMBERSHIP_RATES,
    Booking, BookingStatus,
    RevenueRecord, RevenueCategory,
    Sponsor, SponsorTier,
    Grant, GrantStatus,
    Event, EventCategory,
    Tournament, TournamentStatus,
)

router = APIRouter()
claude_client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

NXS_CONTEXT = (
    "NXS National Complex at 704 Kirkus Street, Proctor MN 55810. "
    "ISG Engineering Project #24688001 (April 2026). "
    "Two legal entities: NXS Development LLC (for-profit operating company) and "
    "NXS Foundation Inc. (501c3 nonprofit — grants, community programs, charitable mission). "
    "Campus: Large Dome 171,700 sqft, Smaller Dome 36,100 sqft, Health Center 15,700 sqft, "
    "2 outdoor soccer fields, campground, 85-unit hotel, 40-unit apartments, 1,656 parking stalls. "
    "Connected to Superior Hiking Trail, Willard Munger State Trail, Carlton County snowmobile corridor."
)

# ── Claude helper ─────────────────────────────────────────────────────────────

async def _claude(system: str, prompt: str, max_tokens: int = 2000) -> str:
    msg = claude_client.messages.create(
        model=settings.CLAUDE_MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text

def _parse_json(raw: str) -> dict | list:
    clean = raw.strip()
    if clean.startswith("```"):
        clean = clean.split("```")[1]
        if clean.startswith("json"):
            clean = clean[4:]
    return json.loads(clean.strip())

# ── Operational data aggregator for briefings ─────────────────────────────────

async def _pull_ops_data(db: AsyncSession) -> dict:
    """
    Aggregate live operational KPIs from all modules.
    Used as context for board briefings, agendas, and the ED report.
    """
    today      = date.today()
    month_start = today.replace(day=1)
    year_start  = today.replace(month=1, day=1)

    # Revenue MTD
    rev_mtd = await db.execute(
        select(func.coalesce(func.sum(RevenueRecord.amount), 0))
        .where(RevenueRecord.date >= month_start)
    )
    # Revenue YTD
    rev_ytd = await db.execute(
        select(func.coalesce(func.sum(RevenueRecord.amount), 0))
        .where(RevenueRecord.date >= year_start)
    )
    # Revenue by category (YTD)
    rev_by_cat = await db.execute(
        select(RevenueRecord.category, func.sum(RevenueRecord.amount))
        .where(RevenueRecord.date >= year_start)
        .group_by(RevenueRecord.category)
    )

    # Members
    active_members = await db.execute(
        select(func.count(Member.id)).where(Member.is_active == True)
    )
    at_risk_members = await db.execute(
        select(func.count(Member.id)).where(
            and_(Member.is_active == True, Member.churn_score >= 0.65)
        )
    )
    members_result = await db.execute(select(Member).where(Member.is_active == True))
    members = members_result.scalars().all()
    mrr = sum(MEMBERSHIP_RATES[m.tier] for m in members)

    # Sponsors
    sponsors_result = await db.execute(
        select(Sponsor).where(Sponsor.is_active == True)
    )
    sponsors = sponsors_result.scalars().all()
    sponsor_arr = sum(float(s.annual_spend) for s in sponsors)
    expiring_90d = sum(1 for s in sponsors if 0 <= (s.contract_end - today).days <= 90)

    # Grants
    grants_result = await db.execute(select(Grant))
    grants = grants_result.scalars().all()
    pipeline_grants = [g for g in grants if g.status not in (GrantStatus.AWARDED, GrantStatus.DECLINED)]
    awarded_ytd = sum(
        float(g.amount_awarded or 0) for g in grants
        if g.status == GrantStatus.AWARDED and g.deadline and g.deadline >= year_start
    )
    pipeline_value = sum(
        float(g.amount_requested or 0) for g in pipeline_grants
    )

    # Events & Tournaments upcoming (next 90 days)
    cutoff90 = today + timedelta(days=90)
    upcoming_events = await db.execute(
        select(func.count(Event.id)).where(
            and_(Event.start_date >= today, Event.start_date <= cutoff90)
        )
    )
    upcoming_tournaments = await db.execute(
        select(func.count(Tournament.id)).where(
            and_(Tournament.start_date >= today, Tournament.start_date <= cutoff90,
                 Tournament.status != TournamentStatus.CANCELLED)
        )
    )

    # Bookings today
    bookings_today = await db.execute(
        select(func.count(Booking.id)).where(
            and_(Booking.booking_date == today, Booking.status == BookingStatus.CONFIRMED)
        )
    )

    return {
        "as_of":             today.isoformat(),
        "revenue": {
            "mtd":           round(float(rev_mtd.scalar() or 0), 0),
            "ytd":           round(float(rev_ytd.scalar() or 0), 0),
            "by_category":   {r[0].value: round(float(r[1]), 0) for r in rev_by_cat.all()},
            "annual_target": 12_500_000,
        },
        "membership": {
            "active":        active_members.scalar() or 0,
            "at_risk":       at_risk_members.scalar() or 0,
            "mrr":           float(mrr),
            "arr":           float(mrr * 12),
        },
        "sponsorship": {
            "active_sponsors":     len(sponsors),
            "annual_revenue":      round(sponsor_arr, 0),
            "expiring_90d":        expiring_90d,
        },
        "grants": {
            "in_pipeline":         len(pipeline_grants),
            "pipeline_value":      round(pipeline_value, 0),
            "awarded_ytd":         round(awarded_ytd, 0),
        },
        "operations": {
            "bookings_today":      bookings_today.scalar() or 0,
            "upcoming_events_90d": upcoming_events.scalar() or 0,
            "upcoming_tournaments_90d": upcoming_tournaments.scalar() or 0,
        },
    }

# ── Schemas ───────────────────────────────────────────────────────────────────

class DirectorCreate(BaseModel):
    name:       str           = Field(..., min_length=1, max_length=255)
    role:       DirectorRole
    entity:     EntityType    = EntityType.BOTH
    email:      Optional[str] = None
    phone:      Optional[str] = None
    bio:        Optional[str] = None
    expertise:  Optional[str] = None
    term_start: Optional[date]= None
    term_end:   Optional[date]= None

class DirectorResponse(BaseModel):
    id: str; name: str; role: DirectorRole; entity: EntityType
    email: Optional[str]; phone: Optional[str]; expertise: Optional[str]
    term_start: Optional[date]; term_end: Optional[date]; is_active: bool
    committees: list[str] = []
    model_config = {"from_attributes": True}

class CommitteeCreate(BaseModel):
    name:    str           = Field(..., min_length=1, max_length=255)
    type:    CommitteeType
    entity:  EntityType    = EntityType.BOTH
    charter: Optional[str] = None

class CommitteeResponse(BaseModel):
    id: str; name: str; type: CommitteeType; entity: EntityType
    charter: Optional[str]; is_active: bool; member_count: int = 0
    model_config = {"from_attributes": True}

class AddCommitteeMember(BaseModel):
    director_id: str
    is_chair:    bool = False
    joined_at:   Optional[date] = None

class MeetingCreate(BaseModel):
    title:          str            = Field(..., min_length=1, max_length=255)
    entity:         EntityType
    committee_id:   Optional[str]  = None
    meeting_type:   MeetingType    = MeetingType.REGULAR
    scheduled_date: datetime
    location:       Optional[str]  = "NXS National Complex, Board Room, Proctor MN"
    notes:          Optional[str]  = None

class MeetingUpdate(BaseModel):
    title:          Optional[str]           = None
    status:         Optional[MeetingStatus] = None
    location:       Optional[str]           = None
    quorum_met:     Optional[bool]          = None
    attendees_count: Optional[int]          = None
    notes:          Optional[str]           = None

class MeetingComplete(BaseModel):
    quorum_met:      bool
    attendees_count: int
    notes:           Optional[str] = None

class MeetingResponse(BaseModel):
    id: str; title: str; entity: EntityType; meeting_type: MeetingType
    status: MeetingStatus; scheduled_date: datetime; location: Optional[str]
    quorum_met: Optional[bool]; attendees_count: Optional[int]
    has_agenda: bool; has_briefing: bool; has_minutes: bool
    resolution_count: int = 0; notes: Optional[str]
    model_config = {"from_attributes": True}

class AgendaRequest(BaseModel):
    focus_areas:    list[str] = Field(default_factory=list)
    include_financials: bool  = True
    include_grants:     bool  = True
    include_operations: bool  = True
    custom_items:   list[str] = Field(default_factory=list)

class MinutesRequest(BaseModel):
    attendees:     list[str]       = Field(default_factory=list)
    action_items:  list[str]       = Field(default_factory=list)
    discussion_notes: Optional[str]= None

class ResolutionCreate(BaseModel):
    meeting_id:     Optional[str]  = None
    resolution_no:  str            = Field(..., min_length=1, max_length=50)
    title:          str            = Field(..., min_length=1, max_length=255)
    body:           str
    effective_date: Optional[date] = None
    notes:          Optional[str]  = None

class ResolutionDraftRequest(BaseModel):
    topic:       str   = Field(..., description="What the resolution should address")
    entity:      EntityType = EntityType.BOTH
    context:     Optional[str] = None

class VoteUpdate(BaseModel):
    votes_for:     int = Field(..., ge=0)
    votes_against: int = Field(..., ge=0)
    votes_abstain: int = Field(0, ge=0)
    notes:         Optional[str] = None

class ResolutionResponse(BaseModel):
    id: str; resolution_no: str; title: str; body: str
    status: ResolutionStatus; votes_for: Optional[int]
    votes_against: Optional[int]; votes_abstain: Optional[int]
    effective_date: Optional[date]; meeting_id: Optional[str]; notes: Optional[str]
    model_config = {"from_attributes": True}

class ExecutiveReportRequest(BaseModel):
    period:          str = "month"   # month / quarter / ytd
    include_outlook: bool = True
    tone:            str = "formal"

class MemoRequest(BaseModel):
    subject:   str
    recipient: str = "Board of Directors"
    from_:     str = Field("Executive Director", alias="from")
    body_context: str
    entity:    EntityType = EntityType.BOTH

class GovernanceSummary(BaseModel):
    total_directors:     int; active_directors: int
    total_committees:    int; active_committees: int
    meetings_ytd:        int; meetings_scheduled: int
    resolutions_ytd:     int; resolutions_passed: int
    next_meeting:        Optional[datetime]
    next_meeting_title:  Optional[str]

# ── Helpers ───────────────────────────────────────────────────────────────────

def _meeting_response(m: BoardMeeting, res_count: int = 0) -> MeetingResponse:
    return MeetingResponse(
        id=m.id, title=m.title, entity=m.entity, meeting_type=m.meeting_type,
        status=m.status, scheduled_date=m.scheduled_date, location=m.location,
        quorum_met=m.quorum_met, attendees_count=m.attendees_count,
        has_agenda=bool(m.ai_agenda), has_briefing=bool(m.ai_briefing),
        has_minutes=bool(m.ai_minutes), resolution_count=res_count, notes=m.notes,
    )

# ── Routes — Directors ────────────────────────────────────────────────────────

@router.get("/directors", response_model=list[DirectorResponse])
async def list_directors(
    entity:    Optional[EntityType] = Query(None),
    is_active: bool                 = Query(True),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(Director).where(Director.is_active == is_active)
    if entity:
        query = query.where(Director.entity == entity)
    result = await db.execute(query.order_by(Director.role, Director.name))
    directors = result.scalars().all()

    # Enrich with committee names
    cm_result = await db.execute(
        select(CommitteeMembership, Committee)
        .join(Committee, CommitteeMembership.committee_id == Committee.id)
        .where(CommitteeMembership.director_id.in_([d.id for d in directors]))
    )
    committees_by_director: dict[str, list[str]] = {}
    for cm, committee in cm_result.all():
        committees_by_director.setdefault(cm.director_id, []).append(committee.name)

    return [
        DirectorResponse(
            id=d.id, name=d.name, role=d.role, entity=d.entity,
            email=d.email, phone=d.phone, expertise=d.expertise,
            term_start=d.term_start, term_end=d.term_end, is_active=d.is_active,
            committees=committees_by_director.get(d.id, []),
        )
        for d in directors
    ]


@router.post("/directors", response_model=DirectorResponse, status_code=status.HTTP_201_CREATED)
async def add_director(
    req: DirectorCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    d = Director(id=str(uuid.uuid4()), **req.model_dump())
    db.add(d)
    await db.flush()
    return DirectorResponse(id=d.id, name=d.name, role=d.role, entity=d.entity,
        email=d.email, phone=d.phone, expertise=d.expertise,
        term_start=d.term_start, term_end=d.term_end, is_active=d.is_active)


# ── Routes — Committees ───────────────────────────────────────────────────────

@router.get("/committees", response_model=list[CommitteeResponse])
async def list_committees(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Committee).where(Committee.is_active == True).order_by(Committee.name))
    committees = result.scalars().all()
    count_result = await db.execute(
        select(CommitteeMembership.committee_id, func.count(CommitteeMembership.id))
        .group_by(CommitteeMembership.committee_id)
    )
    count_map = {row[0]: row[1] for row in count_result.all()}
    return [
        CommitteeResponse(id=c.id, name=c.name, type=c.type, entity=c.entity,
            charter=c.charter, is_active=c.is_active, member_count=count_map.get(c.id, 0))
        for c in committees
    ]


@router.post("/committees", response_model=CommitteeResponse, status_code=status.HTTP_201_CREATED)
async def create_committee(
    req: CommitteeCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    c = Committee(id=str(uuid.uuid4()), **req.model_dump(), is_active=True)
    db.add(c)
    await db.flush()
    return CommitteeResponse(id=c.id, name=c.name, type=c.type, entity=c.entity,
        charter=c.charter, is_active=c.is_active)


@router.post("/committees/{committee_id}/members", status_code=status.HTTP_201_CREATED)
async def add_committee_member(
    committee_id: str,
    req: AddCommitteeMember,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    if not await db.get(Committee, committee_id):
        raise HTTPException(status_code=404, detail="Committee not found")
    if not await db.get(Director, req.director_id):
        raise HTTPException(status_code=404, detail="Director not found")
    cm = CommitteeMembership(id=str(uuid.uuid4()), director_id=req.director_id,
        committee_id=committee_id, is_chair=req.is_chair, joined_at=req.joined_at or date.today())
    db.add(cm)
    await db.flush()
    return {"status": "added"}


# ── Routes — Meetings ─────────────────────────────────────────────────────────

@router.get("/summary", response_model=GovernanceSummary)
async def governance_summary(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    year_start = date.today().replace(month=1, day=1)
    today = date.today()

    directors = await db.execute(select(Director))
    all_dirs   = directors.scalars().all()
    committees = await db.execute(select(Committee))
    all_comms  = committees.scalars().all()

    meetings   = await db.execute(select(BoardMeeting))
    all_mtgs   = meetings.scalars().all()
    mtgs_ytd   = [m for m in all_mtgs if m.scheduled_date.date() >= year_start]
    mtgs_sched = [m for m in all_mtgs if m.status == MeetingStatus.SCHEDULED and m.scheduled_date.date() >= today]

    resolutions = await db.execute(select(Resolution))
    all_res     = resolutions.scalars().all()
    res_ytd     = [r for r in all_res if r.created_at.date() >= year_start]
    res_passed  = [r for r in res_ytd if r.status == ResolutionStatus.PASSED]

    next_mtg = sorted(mtgs_sched, key=lambda m: m.scheduled_date)
    nxt      = next_mtg[0] if next_mtg else None

    return GovernanceSummary(
        total_directors=len(all_dirs),
        active_directors=sum(1 for d in all_dirs if d.is_active),
        total_committees=len(all_comms),
        active_committees=sum(1 for c in all_comms if c.is_active),
        meetings_ytd=len(mtgs_ytd),
        meetings_scheduled=len(mtgs_sched),
        resolutions_ytd=len(res_ytd),
        resolutions_passed=len(res_passed),
        next_meeting=nxt.scheduled_date if nxt else None,
        next_meeting_title=nxt.title if nxt else None,
    )


@router.get("/meetings", response_model=list[MeetingResponse])
async def list_meetings(
    entity:    Optional[EntityType]    = Query(None),
    status_:   Optional[MeetingStatus] = Query(None, alias="status"),
    upcoming:  bool                    = Query(False),
    limit:     int                     = Query(30, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(BoardMeeting)
    filters = []
    if entity:   filters.append(BoardMeeting.entity == entity)
    if status_:  filters.append(BoardMeeting.status == status_)
    if upcoming: filters.append(BoardMeeting.scheduled_date >= datetime.now())
    if filters:  query = query.where(and_(*filters))
    query = query.order_by(BoardMeeting.scheduled_date.desc()).limit(limit)
    result = await db.execute(query)
    meetings = result.scalars().all()

    res_counts = await db.execute(
        select(Resolution.meeting_id, func.count(Resolution.id))
        .group_by(Resolution.meeting_id)
    )
    rc_map = {row[0]: row[1] for row in res_counts.all()}

    return [_meeting_response(m, rc_map.get(m.id, 0)) for m in meetings]


@router.post("/meetings", response_model=MeetingResponse, status_code=status.HTTP_201_CREATED)
async def schedule_meeting(
    req: MeetingCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    m = BoardMeeting(id=str(uuid.uuid4()), title=req.title, entity=req.entity,
        committee_id=req.committee_id, meeting_type=req.meeting_type,
        scheduled_date=req.scheduled_date, location=req.location,
        notes=req.notes, status=MeetingStatus.SCHEDULED, ai_agenda={}, ai_briefing={})
    db.add(m)
    await db.flush()
    return _meeting_response(m)


@router.get("/meetings/{meeting_id}", response_model=MeetingResponse)
async def get_meeting(
    meeting_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    m = await db.get(BoardMeeting, meeting_id)
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found")
    res_count = await db.execute(
        select(func.count(Resolution.id)).where(Resolution.meeting_id == meeting_id)
    )
    return _meeting_response(m, res_count.scalar() or 0)


@router.patch("/meetings/{meeting_id}", response_model=MeetingResponse)
async def update_meeting(
    meeting_id: str, req: MeetingUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    m = await db.get(BoardMeeting, meeting_id)
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found")
    for k, v in req.model_dump(exclude_none=True).items():
        setattr(m, k, v)
    await db.flush()
    return _meeting_response(m)


# ── AI: Agenda Generation ─────────────────────────────────────────────────────

@router.post("/meetings/{meeting_id}/agenda")
async def generate_agenda(
    meeting_id: str,
    req: AgendaRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Claude generates a structured, data-informed meeting agenda.
    Pulls live KPIs and cross-references with past meeting topics.
    """
    m = await db.get(BoardMeeting, meeting_id)
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found")

    ops = await _pull_ops_data(db)

    # Pull recent resolutions for continuity
    recent_res = await db.execute(
        select(Resolution).order_by(Resolution.created_at.desc()).limit(5)
    )
    past_resolutions = [r.title for r in recent_res.scalars().all()]

    system = (
        f"You are the governance AI for {NXS_CONTEXT} "
        "You draft precise, professional board meeting agendas. "
        "Return ONLY valid JSON with this structure: "
        '{"call_to_order": "string", "approval_of_minutes": "string", '
        '"items": [{"order": 1, "title": "string", "type": "report|action|discussion|information", '
        '"presenter": "string", "duration_mins": 10, "description": "string", "data_context": "string"}], '
        '"new_business": "string", "adjournment": "string", "total_duration_mins": 90}. '
        "Make items data-specific — reference actual numbers. No preamble."
    )
    prompt = (
        f"Meeting: {m.title}\n"
        f"Entity: {m.entity.value}\n"
        f"Date: {m.scheduled_date.strftime('%B %d, %Y')}\n"
        f"Type: {m.meeting_type.value}\n"
        f"Focus areas requested: {req.focus_areas or 'standard governance'}\n"
        f"Custom items: {req.custom_items}\n\n"
        f"Current KPIs:\n{json.dumps(ops, indent=2)}\n\n"
        f"Recent resolutions for follow-up: {past_resolutions}\n"
        f"Include financials: {req.include_financials} | grants: {req.include_grants} | operations: {req.include_operations}"
    )

    try:
        raw = await _claude(system, prompt, max_tokens=2500)
        agenda = _parse_json(raw)
        m.ai_agenda = agenda
        await db.flush()
        return {"meeting_id": meeting_id, "agenda": agenda, "generated_at": datetime.utcnow()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agenda generation error: {e}")


# ── AI: Director Briefing Package ────────────────────────────────────────────

@router.post("/meetings/{meeting_id}/briefing")
async def generate_briefing(
    meeting_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Full director briefing package. Pulls live data from every operational
    module and synthesizes into a structured pre-read document.
    Crown jewel of the board module.
    """
    m = await db.get(BoardMeeting, meeting_id)
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found")

    ops = await _pull_ops_data(db)

    # Recent grants
    grants_res = await db.execute(
        select(Grant).order_by(Grant.created_at.desc()).limit(10)
    )
    grants_detail = [
        {"name": g.name, "funder": g.funder, "status": g.status.value,
         "amount": float(g.amount_requested or 0), "deadline": str(g.deadline)}
        for g in grants_res.scalars().all()
    ]

    # Recent events
    events_res = await db.execute(
        select(Event).where(Event.start_date >= date.today())
        .order_by(Event.start_date).limit(5)
    )
    events_detail = [
        {"name": e.name, "sport": e.sport, "date": str(e.start_date),
         "expected_attendance": e.expected_attendance}
        for e in events_res.scalars().all()
    ]

    system = (
        f"You are the governance AI for {NXS_CONTEXT} "
        "Prepare a comprehensive pre-read briefing package for a board of directors meeting. "
        "Return ONLY valid JSON with this structure: "
        '{"executive_summary": "string (3-4 sentences)", '
        '"financial_highlights": {"narrative": "string", "key_metrics": ["string"], "concerns": ["string"]}, '
        '"membership_update": {"narrative": "string", "highlights": ["string"]}, '
        '"sponsorship_update": {"narrative": "string", "highlights": ["string"]}, '
        '"grants_update": {"narrative": "string", "highlights": ["string"], "action_items": ["string"]}, '
        '"operations_update": {"narrative": "string", "highlights": ["string"]}, '
        '"strategic_items": [{"title": "string", "summary": "string", "recommendation": "string"}], '
        '"risks_and_opportunities": [{"type": "risk|opportunity", "title": "string", "detail": "string"}], '
        '"governance_notes": "string"}. '
        "Be specific, data-driven, and board-appropriate. No preamble."
    )
    prompt = (
        f"Meeting: {m.title} | {m.scheduled_date.strftime('%B %d, %Y')} | {m.entity.value}\n\n"
        f"Operational KPIs:\n{json.dumps(ops, indent=2)}\n\n"
        f"Grant pipeline detail:\n{json.dumps(grants_detail, indent=2)}\n\n"
        f"Upcoming events:\n{json.dumps(events_detail, indent=2)}"
    )

    try:
        raw = await _claude(system, prompt, max_tokens=3500)
        briefing = _parse_json(raw)
        m.ai_briefing = briefing
        await db.flush()
        return {
            "meeting_id":     meeting_id,
            "title":          m.title,
            "entity":         m.entity.value,
            "meeting_date":   m.scheduled_date.isoformat(),
            "generated_at":   datetime.utcnow().isoformat(),
            "ops_snapshot":   ops,
            "briefing":       briefing,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Briefing generation error: {e}")


# ── AI: Minutes Drafting ─────────────────────────────────────────────────────

@router.post("/meetings/{meeting_id}/minutes")
async def draft_minutes(
    meeting_id: str,
    req: MinutesRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Claude drafts formal meeting minutes from the AI agenda + secretary's notes.
    Output is plain-text formatted for review and adoption at next meeting.
    """
    m = await db.get(BoardMeeting, meeting_id)
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found")

    agenda_json = json.dumps(m.ai_agenda) if m.ai_agenda else "No agenda on file"

    # Resolutions passed at this meeting
    res_result = await db.execute(
        select(Resolution).where(Resolution.meeting_id == meeting_id)
    )
    resolutions = res_result.scalars().all()
    res_summary = [
        f"{r.resolution_no}: {r.title} — {r.status.value} ({r.votes_for}/{r.votes_against}/{r.votes_abstain})"
        for r in resolutions
    ]

    system = (
        f"You are the corporate secretary AI for {NXS_CONTEXT} "
        "Draft formal, professionally formatted board meeting minutes. "
        "Follow Robert's Rules of Order conventions. "
        "Use clear headers: CALL TO ORDER, ATTENDANCE, APPROVAL OF PREVIOUS MINUTES, "
        "REPORTS, OLD BUSINESS, NEW BUSINESS, RESOLUTIONS, ACTION ITEMS, ADJOURNMENT. "
        "Write in the third person, past tense. Be concise but complete. "
        "Include a signature block for Chair and Secretary."
    )
    prompt = (
        f"Meeting: {m.title}\n"
        f"Entity: {m.entity.value}\n"
        f"Date and time: {m.scheduled_date.strftime('%A, %B %d, %Y at %I:%M %p CT')}\n"
        f"Location: {m.location or 'NXS National Complex'}\n"
        f"Attendees ({m.attendees_count or len(req.attendees)}): {', '.join(req.attendees) or 'See attendance sheet'}\n"
        f"Quorum met: {m.quorum_met}\n\n"
        f"Agenda used:\n{agenda_json}\n\n"
        f"Resolutions voted on: {res_summary or 'None'}\n\n"
        f"Secretary's discussion notes:\n{req.discussion_notes or 'None provided'}\n\n"
        f"Action items captured:\n{chr(10).join(req.action_items) or 'None'}"
    )

    try:
        minutes_text = await _claude(system, prompt, max_tokens=3000)
        m.ai_minutes = minutes_text
        m.status     = MeetingStatus.COMPLETED
        await db.flush()
        return {
            "meeting_id":   meeting_id,
            "minutes":      minutes_text,
            "generated_at": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Minutes drafting error: {e}")


# ── Routes — Resolutions ──────────────────────────────────────────────────────

@router.get("/resolutions", response_model=list[ResolutionResponse])
async def list_resolutions(
    status_: Optional[ResolutionStatus] = Query(None, alias="status"),
    limit:   int                         = Query(50, ge=1, le=200),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(Resolution)
    if status_:
        query = query.where(Resolution.status == status_)
    result = await db.execute(query.order_by(Resolution.resolution_no.desc()).limit(limit))
    return [
        ResolutionResponse(
            id=r.id, resolution_no=r.resolution_no, title=r.title, body=r.body,
            status=r.status, votes_for=r.votes_for, votes_against=r.votes_against,
            votes_abstain=r.votes_abstain, effective_date=r.effective_date,
            meeting_id=r.meeting_id, notes=r.notes,
        )
        for r in result.scalars().all()
    ]


@router.post("/resolutions", response_model=ResolutionResponse, status_code=status.HTTP_201_CREATED)
async def create_resolution(
    req: ResolutionCreate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    r = Resolution(id=str(uuid.uuid4()), meeting_id=req.meeting_id,
        resolution_no=req.resolution_no, title=req.title, body=req.body,
        status=ResolutionStatus.DRAFT, effective_date=req.effective_date, notes=req.notes)
    db.add(r)
    await db.flush()
    return ResolutionResponse(id=r.id, resolution_no=r.resolution_no, title=r.title,
        body=r.body, status=r.status, votes_for=None, votes_against=None,
        votes_abstain=None, effective_date=r.effective_date, meeting_id=r.meeting_id, notes=r.notes)


@router.post("/resolutions/draft")
async def draft_resolution(
    req: ResolutionDraftRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
):
    """Claude drafts a formal board/foundation resolution from a topic brief."""
    system = (
        f"You are the corporate secretary AI for {NXS_CONTEXT} "
        f"Draft a formal {req.entity.value} board resolution using proper parliamentary language. "
        "Structure: WHEREAS (2-3 recitals), RESOLVED (operative clauses), signature/date block. "
        "Use 'BE IT RESOLVED THAT' for main clauses. Be precise, legally sound, and board-appropriate. "
        "Return ONLY the resolution text — no JSON, no preamble."
    )
    prompt = f"Topic: {req.topic}\nContext: {req.context or 'Standard resolution'}\nDate: {date.today()}"
    try:
        text = await _claude(system, prompt, max_tokens=1000)
        return {"draft": text, "entity": req.entity.value, "generated_at": datetime.utcnow()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Resolution draft error: {e}")


@router.patch("/resolutions/{resolution_id}/vote", response_model=ResolutionResponse)
async def record_vote(
    resolution_id: str, req: VoteUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    r = await db.get(Resolution, resolution_id)
    if not r:
        raise HTTPException(status_code=404, detail="Resolution not found")
    r.votes_for      = req.votes_for
    r.votes_against  = req.votes_against
    r.votes_abstain  = req.votes_abstain
    r.status = ResolutionStatus.PASSED if req.votes_for > req.votes_against else ResolutionStatus.FAILED
    if req.notes:
        r.notes = req.notes
    await db.flush()
    return ResolutionResponse(id=r.id, resolution_no=r.resolution_no, title=r.title,
        body=r.body, status=r.status, votes_for=r.votes_for, votes_against=r.votes_against,
        votes_abstain=r.votes_abstain, effective_date=r.effective_date,
        meeting_id=r.meeting_id, notes=r.notes)


# ── AI: Executive Report ──────────────────────────────────────────────────────

@router.post("/report/executive")
async def executive_report(
    req: ExecutiveReportRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Claude drafts a comprehensive Executive Director's report for the board.
    Synthesizes all operational modules into a cohesive narrative.
    """
    ops = await _pull_ops_data(db)

    PERIOD_LABELS = {"month": "Month-to-Date", "quarter": "Quarter-to-Date", "ytd": "Year-to-Date"}
    label = PERIOD_LABELS.get(req.period, req.period)

    system = (
        f"You are the Executive Director of {NXS_CONTEXT} "
        f"Write a comprehensive {label} Executive Director's report for the Board of Directors. "
        "The report should be professional, thorough, and action-oriented. "
        "Structure with clear sections: Executive Summary, Financial Performance, "
        "Membership & Utilization, Sponsorship, Grants & Foundation, Events & Programs, "
        "Facilities & Operations, Key Risks, Strategic Priorities, Outlook. "
        "Reference specific numbers from the data provided. "
        f"Tone: {req.tone}. "
        "Include an outlook section with 3-5 strategic priorities if requested. "
        "Write in first person as the Executive Director."
    )
    prompt = (
        f"Period: {label}\n"
        f"Report date: {date.today().strftime('%B %d, %Y')}\n\n"
        f"Operational data:\n{json.dumps(ops, indent=2)}"
    )

    try:
        report = await _claude(system, prompt, max_tokens=4000)
        return {
            "period":       req.period,
            "report_date":  date.today().isoformat(),
            "report":       report,
            "ops_data":     ops,
            "generated_at": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Report generation error: {e}")


# ── AI: Governance Memo ───────────────────────────────────────────────────────

@router.post("/memo")
async def governance_memo(
    req: MemoRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
):
    """Claude drafts a formal governance communication / board memo."""
    system = (
        f"You are a governance communications AI for {NXS_CONTEXT} "
        "Draft a formal internal governance memorandum. "
        "Use standard memo format: TO / FROM / DATE / RE / body paragraphs / action requested. "
        "Be clear, professional, and appropriately formal for board-level communication."
    )
    prompt = (
        f"TO: {req.recipient}\n"
        f"FROM: {req.from_}\n"
        f"DATE: {date.today().strftime('%B %d, %Y')}\n"
        f"ENTITY: {req.entity.value}\n"
        f"RE: {req.subject}\n\n"
        f"Context and content to cover:\n{req.body_context}"
    )
    try:
        memo = await _claude(system, prompt, max_tokens=1500)
        return {"memo": memo, "generated_at": datetime.utcnow().isoformat()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Memo generation error: {e}")


# ── LPF Board Seed Data ───────────────────────────────────────────────────────
# Source: LPF Board of Directors Governance Package (March 2026)
# Board: 11 voting + 4 advisory + 2 youth = 15-17 total
# Give/Get: $2,500 minimum per director annually
# Terms: 2-year terms, renewable · Max 6 years (3 terms)
# DEI targets: 40% gender diversity, 40% POC, 2 members w/ lived access barriers

LPF_BOARD_POSITIONS = [
    # Executive Officers (4 seats)
    {"name": "Board Chair",      "role": DirectorRole.CHAIR,       "entity": EntityType.BOTH,
     "expertise": "Strategic leadership, public speaking, fundraising, nonprofit governance",
     "bio": "Prominent community leader with nonprofit experience. Ideal: former college president, retired CEO, or civic leader. 10-15 hrs/month."},
    {"name": "Vice Chair",       "role": DirectorRole.VICE_CHAIR,  "entity": EntityType.BOTH,
     "expertise": "Strategic thinking, relationship building, organizational development",
     "bio": "Rising leader prepared to advance to Chair. Current nonprofit exec or senior business leader. 8-10 hrs/month."},
    {"name": "Treasurer",        "role": DirectorRole.TREASURER,   "entity": EntityType.BOTH,
     "expertise": "CPA/CFO, nonprofit financial compliance, investment management",
     "bio": "CPA or CFO with nonprofit financial expertise. Partner at accounting firm or corporate CFO. 8-10 hrs/month."},
    {"name": "Secretary",        "role": DirectorRole.SECRETARY,   "entity": EntityType.BOTH,
     "expertise": "Documentation, compliance, policy development, IRS filings",
     "bio": "Attorney, paralegal, or governance professional. Detail-oriented. 5-7 hrs/month."},
    # Voting Members (7 seats)
    {"name": "Development Chair","role": DirectorRole.DIRECTOR,    "entity": EntityType.BOTH,
     "expertise": "Major gifts, planned giving, fundraising strategy, high-net-worth relationships",
     "bio": "Foundation exec or development director. Give/Get: $10K+ or raise $50K+/yr."},
    {"name": "Sports & Athletics Representative", "role": DirectorRole.DIRECTOR, "entity": EntityType.BOTH,
     "expertise": "Professional athlete, athletic director, sports agent, NIL oversight",
     "bio": "Pro sports connection, college athletics access, athlete ambassador recruitment."},
    {"name": "Education Representative", "role": DirectorRole.DIRECTOR, "entity": EntityType.BOTH,
     "expertise": "Academic partnerships, scholarship criteria, school district relationships",
     "bio": "School superintendent, principal, or professor. Connects Foundation to schools."},
    {"name": "Healthcare Partner",       "role": DirectorRole.DIRECTOR, "entity": EntityType.BOTH,
     "expertise": "Pediatrics, public health, injury prevention, wellness programs",
     "bio": "Pediatrician, hospital administrator, or public health official. Partners with TCO."},
    {"name": "Corporate Representative", "role": DirectorRole.DIRECTOR, "entity": EntityType.BOTH,
     "expertise": "Fortune 500 or major regional employer, CSR programs, corporate partnerships",
     "bio": "C-suite executive. Commits corporate sponsorship annually."},
    {"name": "Technology & Innovation Director", "role": DirectorRole.DIRECTOR, "entity": EntityType.BOTH,
     "expertise": "Platform development, data analytics, tech strategy, innovation ecosystem",
     "bio": "Tech entrepreneur, CTO, or CIO. Pro bono tech services contribution."},
    {"name": "Parent & Community Representative", "role": DirectorRole.DIRECTOR, "entity": EntityType.BOTH,
     "expertise": "Family voice, program accessibility, community needs, grassroots outreach",
     "bio": "PTA leader, community organizer, youth coach. Lived experience of sports access barriers preferred."},
    # Non-Voting Advisory (4 seats)
    {"name": "Legal Counsel (Advisory)",       "role": DirectorRole.ADVISORY, "entity": EntityType.BOTH,
     "expertise": "Nonprofit law, 501c3 compliance, risk management, contract review",
     "bio": "Partner at nonprofit law firm. Pro bono services valued at $25K+/yr."},
    {"name": "Marketing & PR Expert (Advisory)","role": DirectorRole.ADVISORY, "entity": EntityType.BOTH,
     "expertise": "Brand strategy, PR campaigns, crisis communications, social media",
     "bio": "Agency owner or CMO. Quarterly strategy sessions + pro bono or agency discount."},
    {"name": "Financial Advisor (Advisory)",   "role": DirectorRole.ADVISORY, "entity": EntityType.BOTH,
     "expertise": "Wealth management, investment policy, endowment, nonprofit investing",
     "bio": "Wealth management professional. Quarterly reviews."},
    {"name": "Government Relations (Advisory)","role": DirectorRole.ADVISORY, "entity": EntityType.BOTH,
     "expertise": "Policy advocacy, public funding, IRRRB/DEED/LCCMR, government contracts",
     "bio": "Former elected official or government affairs executive. Key to IRRRB and state grant access."},
    # Youth Representatives (2 seats)
    {"name": "Youth Representative — Seat A",  "role": DirectorRole.ADVISORY, "entity": EntityType.FOUNDATION,
     "expertise": "Program participant voice, peer outreach, lived experience of access barriers",
     "bio": "Program alumnus or participant, ages 16-21. $500 scholarship stipend. 1-year renewable term. Non-voting."},
    {"name": "Youth Representative — Seat B",  "role": DirectorRole.ADVISORY, "entity": EntityType.FOUNDATION,
     "expertise": "Youth voice, program feedback, community ambassador",
     "bio": "Program alumnus or participant, ages 16-21. $500 scholarship stipend. 1-year renewable term. Non-voting."},
]

LPF_COMMITTEES = [
    {"name": "Executive Committee",            "type": CommitteeType.EXECUTIVE,
     "charter": "Acts on behalf of full board between meetings. Strategic decisions, crisis management, Executive Director oversight. Meets monthly. Chair: Board Chair."},
    {"name": "Finance & Audit Committee",      "type": CommitteeType.FINANCE_AUDIT,
     "charter": "Budget approval, financial reporting, audit management, investment oversight, IRS 990 compliance. Meets monthly. Chair: Treasurer."},
    {"name": "Development & Fundraising Committee", "type": CommitteeType.DEVELOPMENT_FUNDRAISING,
     "charter": "Annual fund, major gifts, grant strategy, events planning, donor stewardship. IRRRB/DEED/LCCMR grant oversight. Meets monthly. Chair: Development Chair."},
    {"name": "Programs & Impact Committee",    "type": CommitteeType.PROGRAMS_IMPACT,
     "charter": "Program evaluation, impact metrics, new initiative approval, youth outcomes. Reviews scholarship criteria. Meets bi-monthly. Chair: Program Committee Chair."},
    {"name": "Governance & Nominations Committee", "type": CommitteeType.GOVERNANCE_NOMINATIONS,
     "charter": "Board recruitment, performance review, policy updates, succession planning, DEI audit. Meets quarterly. Chair: Board Chair."},
    {"name": "Marketing & Communications Committee", "type": CommitteeType.MARKETING_COMMUNICATIONS,
     "charter": "Brand strategy (#TimeToLevelUP), media relations, social media, community engagement, NIL program oversight. Meets bi-monthly. Chair: Corporate Rep."},
    {"name": "Facilities & Operations Committee", "type": CommitteeType.FACILITIES_OPERATIONS,
     "charter": "NXS facility oversight, safety compliance, technology strategy (SportsKey/PuttView/TrackMan), vendor management. Meets quarterly. Chair: Technology Leader."},
]

LPF_BOARD_DEI = {
    "gender_diversity_target":  "Minimum 40% representation of any single gender",
    "racial_ethnic_target":     "Minimum 40% board members of color",
    "geographic_diversity":     "Representation from across greater Duluth-Superior region",
    "age_diversity":            "Blend of emerging leaders (under 40) and experienced executives",
    "lived_experience_minimum": "Minimum 2 board members who personally navigated youth sports access barriers",
    "annual_dei_audit":         "Governance Committee reviews board composition vs diversity targets annually",
    "give_get_minimum":         "$2,500 per director annually (personal gift or equivalent raised)",
    "attendance_minimum":       "75%+ of full board and assigned committee meetings",
    "term_structure":           "2-year terms, renewable. Maximum 6 years (3 terms) total.",
    "youth_rep_stipend":        "$500/year scholarship stipend per youth representative",
}


@router.post("/seed-lpf-board", status_code=status.HTTP_201_CREATED)
async def seed_lpf_board(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """
    Seeds the LPF Board of Directors governance structure from the
    official Level Playing Field Foundation Board Governance Package (March 2026).

    Creates:
      - 17 board position records (11 voting + 4 advisory + 2 youth)
      - 7 standing committees (matching LPF governance doc exactly)
      - Committee memberships (chair assignments per governance structure)

    Idempotent — skips positions that already exist by name.
    """
    from datetime import date
    existing_r = await db.execute(select(Director.name))
    existing_names = {r[0] for r in existing_r.all()}
    existing_c_r   = await db.execute(select(Committee.name))
    existing_comm  = {r[0] for r in existing_c_r.all()}

    # Create directors
    director_map: dict[str, Director] = {}
    today = date.today()
    created_dirs = 0
    for pos in LPF_BOARD_POSITIONS:
        if pos["name"] in existing_names:
            existing_d = await db.execute(select(Director).where(Director.name == pos["name"]))
            d = existing_d.scalar_one_or_none()
            if d:
                director_map[pos["name"]] = d
            continue
        d = Director(
            id=str(uuid.uuid4()),
            name=pos["name"],
            role=pos["role"],
            entity=pos["entity"],
            bio=pos.get("bio"),
            expertise=pos.get("expertise"),
            is_active=True,
            term_start=today,
            term_end=date(today.year + 2, today.month, today.day),
        )
        db.add(d)
        director_map[pos["name"]] = d
        created_dirs += 1

    await db.flush()  # get IDs

    # Create committees
    comm_map: dict[str, Committee] = {}
    created_comms = 0
    for comm_data in LPF_COMMITTEES:
        if comm_data["name"] in existing_comm:
            existing_c = await db.execute(select(Committee).where(Committee.name == comm_data["name"]))
            c = existing_c.scalar_one_or_none()
            if c:
                comm_map[comm_data["name"]] = c
            continue
        c = Committee(
            id=str(uuid.uuid4()),
            name=comm_data["name"],
            type=comm_data["type"],
            entity=EntityType.BOTH,
            charter=comm_data.get("charter"),
            is_active=True,
        )
        db.add(c)
        comm_map[comm_data["name"]] = c
        created_comms += 1

    await db.flush()

    # Wire committee chairs per governance doc
    CHAIR_ASSIGNMENTS = {
        "Executive Committee":              ["Board Chair", "Vice Chair", "Treasurer", "Secretary"],
        "Finance & Audit Committee":        ["Treasurer"],
        "Development & Fundraising Committee": ["Development Chair"],
        "Programs & Impact Committee":      ["Education Representative"],
        "Governance & Nominations Committee": ["Board Chair"],
        "Marketing & Communications Committee": ["Corporate Representative"],
        "Facilities & Operations Committee": ["Technology & Innovation Director"],
    }
    memberships_created = 0
    for comm_name, chairs in CHAIR_ASSIGNMENTS.items():
        comm = comm_map.get(comm_name)
        if not comm:
            continue
        for chair_name in chairs:
            d = director_map.get(chair_name)
            if not d:
                continue
            # Check if membership already exists
            existing_m = await db.execute(
                select(CommitteeMembership).where(
                    and_(CommitteeMembership.director_id == d.id,
                         CommitteeMembership.committee_id == comm.id)
                )
            )
            if existing_m.scalar_one_or_none():
                continue
            cm = CommitteeMembership(
                id=str(uuid.uuid4()),
                director_id=d.id,
                committee_id=comm.id,
                is_chair=(chair_name == chairs[0]),
                joined_at=today,
            )
            db.add(cm)
            memberships_created += 1

    await db.flush()

    return {
        "created_directors":   created_dirs,
        "created_committees":  created_comms,
        "memberships_created": memberships_created,
        "board_structure":     "15-17 members (11 voting + 4 advisory + 2 youth reps)",
        "give_get":            "$2,500 minimum per director annually",
        "dei_targets":         LPF_BOARD_DEI,
        "tech_stack":          {"program_mgmt": "SportsKey", "fundraising": "OneCause",
                                "ecommerce": "WooCommerce", "accounting": "QuickBooks",
                                "payments": "Stripe", "golf": "TrackMan", "putting_ar": "PuttView AR (EXCLUSIVE)"},
    }
