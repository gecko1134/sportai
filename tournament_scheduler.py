"""
AI Tournament Scheduler — NXS National Complex

The core intelligence module. Claude generates complete, conflict-free
tournament schedules optimized for:
  - Court/field utilization (minimize idle courts)
  - Team rest windows (enforce configurable minimum gaps)
  - Revenue maximization (prime time courts for finals)
  - Fairness (balanced pool seeding, equitable court rotation)
  - Operator flexibility (arbitrary start/end hours, court count)

Endpoints:
  POST   /api/tournaments/                    → create tournament (staff+)
  GET    /api/tournaments/                    → list tournaments (staff+)
  GET    /api/tournaments/{id}                → tournament detail
  PATCH  /api/tournaments/{id}                → update metadata (staff+)
  DELETE /api/tournaments/{id}                → cancel (admin)

  POST   /api/tournaments/{id}/teams          → register team
  GET    /api/tournaments/{id}/teams          → list teams
  DELETE /api/tournaments/{id}/teams/{tid}    → remove team (staff+)

  POST   /api/tournaments/{id}/generate       → AI schedule generation (staff+)
  GET    /api/tournaments/{id}/schedule       → full schedule view
  GET    /api/tournaments/{id}/bracket        → bracket structure
  PATCH  /api/tournaments/{id}/games/{gid}    → update game score/status (staff+)

  GET    /api/tournaments/{id}/revenue        → revenue projection + actuals
  GET    /api/tournaments/stats               → portfolio KPIs (staff+)
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from pydantic import BaseModel, Field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional
import anthropic
import json
import uuid
import math

from core.database import get_db
from core.auth import require_role, get_current_user
from core.config import settings
from models.user import User, UserRole
from models.domain import (
    Tournament, TournamentFormat, TournamentStatus,
    TournamentTeam, TournamentGame, GameStatus,
    Facility,
)

router = APIRouter()
claude_client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)


# ── AI helper ─────────────────────────────────────────────────────────────────

async def _claude(system: str, prompt: str, max_tokens: int = 4000) -> str:
    msg = claude_client.messages.create(
        model=settings.CLAUDE_MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class TournamentCreate(BaseModel):
    name:               str              = Field(..., min_length=1, max_length=255)
    sport:              str              = Field(..., max_length=100)
    format:             TournamentFormat
    facility_id:        Optional[str]    = None
    start_date:         date
    end_date:           date
    max_teams:          int              = Field(16, ge=2, le=256)
    pool_count:         Optional[int]    = Field(None, ge=2, le=32)
    courts_available:   int              = Field(4, ge=1, le=32)
    game_duration_mins: int              = Field(60, ge=15, le=240)
    break_mins:         int              = Field(15, ge=0, le=60)
    start_hour:         int              = Field(8, ge=5, le=14)
    end_hour:           int              = Field(20, ge=14, le=23)
    entry_fee:          Decimal          = Field(Decimal("0"), ge=0)
    organizer_name:     Optional[str]    = None
    organizer_email:    Optional[str]    = None
    notes:              Optional[str]    = None


class TournamentUpdate(BaseModel):
    name:             Optional[str]               = None
    status:           Optional[TournamentStatus]  = None
    courts_available: Optional[int]               = None
    entry_fee:        Optional[Decimal]           = None
    organizer_name:   Optional[str]               = None
    organizer_email:  Optional[str]               = None
    notes:            Optional[str]               = None


class TeamCreate(BaseModel):
    name:          str           = Field(..., min_length=1, max_length=255)
    contact_name:  Optional[str] = None
    contact_email: Optional[str] = None
    seed:          Optional[int] = None


class GameScoreUpdate(BaseModel):
    score_a:   int              = Field(..., ge=0)
    score_b:   int              = Field(..., ge=0)
    status:    GameStatus       = GameStatus.COMPLETED
    notes:     Optional[str]    = None


class TournamentResponse(BaseModel):
    id:                    str
    name:                  str
    sport:                 str
    format:                TournamentFormat
    status:                TournamentStatus
    facility_id:           Optional[str]
    start_date:            date
    end_date:              date
    duration_days:         int
    max_teams:             int
    registered_teams:      int
    pool_count:            Optional[int]
    courts_available:      int
    game_duration_mins:    int
    break_mins:            int
    start_hour:            int
    end_hour:              int
    entry_fee:             float
    revenue_projected:     Optional[float]
    revenue_actual:        Optional[float]
    ai_generated_at:       Optional[datetime]
    ai_optimization_notes: Optional[str]
    organizer_name:        Optional[str]
    organizer_email:       Optional[str]
    has_schedule:          bool

    model_config = {"from_attributes": True}


class TeamResponse(BaseModel):
    id:             str
    tournament_id:  str
    name:           str
    contact_name:   Optional[str]
    contact_email:  Optional[str]
    pool_number:    Optional[int]
    seed:           Optional[int]
    wins:           int
    losses:         int
    ties:           int
    points_for:     int
    points_against: int
    point_diff:     int
    eliminated:     bool

    model_config = {"from_attributes": True}


class GameResponse(BaseModel):
    id:               str
    round_name:       str
    round_number:     int
    game_number:      int
    bracket_position: Optional[str]
    court_number:     int
    team_a_name:      Optional[str]
    team_b_name:      Optional[str]
    scheduled_start:  datetime
    scheduled_end:    datetime
    score_a:          Optional[int]
    score_b:          Optional[int]
    winner_name:      Optional[str]
    status:           GameStatus


class ScheduleDay(BaseModel):
    date:         str
    games:        list[GameResponse]
    courts_used:  int
    total_games:  int


class FullSchedule(BaseModel):
    tournament_id:   str
    tournament_name: str
    format:          TournamentFormat
    days:            list[ScheduleDay]
    total_games:     int
    ai_notes:        Optional[str]


class BracketRound(BaseModel):
    round_name:   str
    round_number: int
    games:        list[GameResponse]


class BracketView(BaseModel):
    tournament_id:   str
    tournament_name: str
    format:          TournamentFormat
    rounds:          list[BracketRound]


class RevenueProjection(BaseModel):
    tournament_id:      str
    tournament_name:    str
    entry_fee:          float
    registered_teams:   int
    registration_rev:   float
    concession_estimate: float
    parking_estimate:   float
    spectator_estimate: float
    total_projected:    float
    total_actual:       Optional[float]
    roi_pct:            Optional[float]


class TournamentStats(BaseModel):
    total_tournaments:    int
    active_tournaments:   int
    upcoming_tournaments: int
    completed_tournaments: int
    total_teams_ytd:      int
    total_revenue_ytd:    float
    avg_teams_per_event:  float
    most_popular_sport:   Optional[str]
    most_popular_format:  Optional[str]


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _team_name_map(db: AsyncSession, tournament_id: str) -> dict[str, str]:
    result = await db.execute(
        select(TournamentTeam).where(TournamentTeam.tournament_id == tournament_id)
    )
    return {t.id: t.name for t in result.scalars().all()}


def _to_tournament_response(t: Tournament, team_count: int = 0) -> TournamentResponse:
    return TournamentResponse(
        id=t.id,
        name=t.name,
        sport=t.sport,
        format=t.format,
        status=t.status,
        facility_id=t.facility_id,
        start_date=t.start_date,
        end_date=t.end_date,
        duration_days=max(1, (t.end_date - t.start_date).days + 1),
        max_teams=t.max_teams,
        registered_teams=team_count,
        pool_count=t.pool_count,
        courts_available=t.courts_available,
        game_duration_mins=t.game_duration_mins,
        break_mins=t.break_mins,
        start_hour=t.start_hour,
        end_hour=t.end_hour,
        entry_fee=float(t.entry_fee or 0),
        revenue_projected=float(t.revenue_projected) if t.revenue_projected else None,
        revenue_actual=float(t.revenue_actual) if t.revenue_actual else None,
        ai_generated_at=t.ai_generated_at,
        ai_optimization_notes=t.ai_optimization_notes,
        organizer_name=t.organizer_name,
        organizer_email=t.organizer_email,
        has_schedule=bool(t.ai_schedule),
    )


def _to_team_response(t: TournamentTeam) -> TeamResponse:
    return TeamResponse(
        id=t.id,
        tournament_id=t.tournament_id,
        name=t.name,
        contact_name=t.contact_name,
        contact_email=t.contact_email,
        pool_number=t.pool_number,
        seed=t.seed,
        wins=t.wins,
        losses=t.losses,
        ties=t.ties,
        points_for=t.points_for,
        points_against=t.points_against,
        point_diff=(t.points_for or 0) - (t.points_against or 0),
        eliminated=t.eliminated,
    )


def _to_game_response(g: TournamentGame, name_map: dict) -> GameResponse:
    return GameResponse(
        id=g.id,
        round_name=g.round_name,
        round_number=g.round_number,
        game_number=g.game_number,
        bracket_position=g.bracket_position,
        court_number=g.court_number,
        team_a_name=name_map.get(g.team_a_id) if g.team_a_id else "TBD",
        team_b_name=name_map.get(g.team_b_id) if g.team_b_id else "TBD",
        scheduled_start=g.scheduled_start,
        scheduled_end=g.scheduled_end,
        score_a=g.score_a,
        score_b=g.score_b,
        winner_name=name_map.get(g.winner_id) if g.winner_id else None,
        status=g.status,
    )


# ── AI Schedule Generation ────────────────────────────────────────────────────

def _build_schedule_prompt(tournament: Tournament, teams: list[TournamentTeam]) -> tuple[str, str]:
    """Construct the system + user prompts for Claude schedule generation."""

    slot_mins = tournament.game_duration_mins + tournament.break_mins
    day_mins = (tournament.end_hour - tournament.start_hour) * 60
    slots_per_court_per_day = day_mins // slot_mins
    total_daily_capacity = slots_per_court_per_day * tournament.courts_available
    n_teams = len(teams)
    n_days = max(1, (tournament.end_date - tournament.start_date).days + 1)

    # Compute games required by format
    if tournament.format == TournamentFormat.ROUND_ROBIN:
        games_needed = (n_teams * (n_teams - 1)) // 2
    elif tournament.format == TournamentFormat.SINGLE_ELIMINATION:
        games_needed = n_teams - 1
    elif tournament.format == TournamentFormat.DOUBLE_ELIMINATION:
        games_needed = (n_teams - 1) * 2
    elif tournament.format == TournamentFormat.POOL_PLAY_ONLY:
        pools = tournament.pool_count or max(2, n_teams // 4)
        teams_per_pool = math.ceil(n_teams / pools)
        games_needed = pools * ((teams_per_pool * (teams_per_pool - 1)) // 2)
    else:  # POOL_PLAY_BRACKET
        pools = tournament.pool_count or max(2, n_teams // 4)
        teams_per_pool = math.ceil(n_teams / pools)
        pool_games = pools * ((teams_per_pool * (teams_per_pool - 1)) // 2)
        bracket_teams = pools * 2  # top 2 from each pool advance
        bracket_games = bracket_teams - 1
        games_needed = pool_games + bracket_games

    team_list = [
        {"id": t.id, "name": t.name, "seed": t.seed, "pool": t.pool_number}
        for t in teams
    ]

    system = """You are the NXS SportAI Tournament Scheduling Engine for NXS National Complex, Proctor MN.
Your job is to generate a complete, conflict-free tournament schedule optimized for:
1. Court utilization — keep all courts active; minimize idle time
2. Team rest windows — no team plays twice within 60 minutes
3. Revenue optimization — schedule finals/semis in prime evening hours
4. Fairness — balanced court rotation; no team uses same court consecutively
5. Operator ease — clean logical round progression, clear labeling

Return ONLY a valid JSON object with this exact structure (no markdown, no preamble):
{
  "optimization_notes": "string — 2-3 sentences explaining key scheduling decisions",
  "warnings": ["any constraint violations or scheduling notes"],
  "rounds": [
    {
      "round_number": 1,
      "round_name": "Pool A",
      "games": [
        {
          "game_number": 1,
          "bracket_position": "A1",
          "court_number": 1,
          "team_a_id": "uuid",
          "team_b_id": "uuid",
          "scheduled_start": "2026-06-01T08:00:00",
          "scheduled_end": "2026-06-01T09:00:00",
          "notes": ""
        }
      ]
    }
  ]
}

All scheduled_start/end must be ISO 8601 datetime strings.
Court numbers run 1 through courts_available.
Ensure no team has two games with overlapping or insufficient rest time (<60 min gap).
For elimination rounds, use team_a_id and team_b_id as null with bracket_position like 'W1vW2' to indicate matchup source."""

    user = f"""Tournament Configuration:
- Name: {tournament.name}
- Sport: {tournament.sport}
- Format: {tournament.format.value}
- Start Date: {tournament.start_date} (Day 1 starts at {tournament.start_hour}:00)
- End Date: {tournament.end_date} (Last game by {tournament.end_hour}:00)
- Total Days: {n_days}
- Courts Available: {tournament.courts_available}
- Game Duration: {tournament.game_duration_mins} minutes
- Break Between Games (same court): {tournament.break_mins} minutes
- Slots per court per day: {slots_per_court_per_day}
- Total daily capacity: {total_daily_capacity} games
- Pool Count: {tournament.pool_count or 'auto'}
- Games Required: ~{games_needed}

Teams ({n_teams} registered):
{json.dumps(team_list, indent=2)}

Generate the complete schedule for all rounds."""

    return system, user


async def _persist_schedule(
    db: AsyncSession,
    tournament: Tournament,
    schedule_data: dict,
    teams: list[TournamentTeam],
) -> None:
    """Parse Claude's JSON schedule and write TournamentGame rows."""

    # Clear any existing games
    existing = await db.execute(
        select(TournamentGame).where(TournamentGame.tournament_id == tournament.id)
    )
    for g in existing.scalars().all():
        await db.delete(g)

    team_id_set = {t.id for t in teams}
    game_num_global = 0

    for rnd in schedule_data.get("rounds", []):
        round_number = rnd.get("round_number", 1)
        round_name   = rnd.get("round_name", f"Round {round_number}")

        for g in rnd.get("games", []):
            game_num_global += 1
            team_a = g.get("team_a_id")
            team_b = g.get("team_b_id")

            # Validate team IDs exist
            if team_a and team_a not in team_id_set:
                team_a = None
            if team_b and team_b not in team_id_set:
                team_b = None

            start_dt = datetime.fromisoformat(g["scheduled_start"])
            end_dt   = datetime.fromisoformat(g["scheduled_end"])

            game = TournamentGame(
                id=str(uuid.uuid4()),
                tournament_id=tournament.id,
                round_name=round_name,
                round_number=round_number,
                game_number=g.get("game_number", game_num_global),
                bracket_position=g.get("bracket_position"),
                court_number=g.get("court_number", 1),
                team_a_id=team_a,
                team_b_id=team_b,
                scheduled_start=start_dt,
                scheduled_end=end_dt,
                notes=g.get("notes"),
                status=GameStatus.SCHEDULED,
            )
            db.add(game)

    # Assign pools to teams if pool play format
    fmt = tournament.format
    if fmt in (TournamentFormat.POOL_PLAY_BRACKET, TournamentFormat.POOL_PLAY_ONLY):
        pools = tournament.pool_count or max(2, len(teams) // 4)
        for i, team in enumerate(teams):
            team.pool_number = (i % pools) + 1

    # Update tournament revenue projection
    n_teams = len(teams)
    entry_rev = float(tournament.entry_fee or 0) * n_teams
    concession = n_teams * 8 * 12.0        # 8 players × $12 avg spend
    spectator  = n_teams * 15 * 8.0        # 15 spectators/team × $8 parking
    tournament.revenue_projected = Decimal(str(round(entry_rev + concession + spectator, 2)))


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/stats", response_model=TournamentStats)
async def tournament_stats(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Tournament))
    tournaments = result.scalars().all()

    today = date.today()
    year_start = today.replace(month=1, day=1)
    active   = [t for t in tournaments if t.status == TournamentStatus.IN_PROGRESS]
    upcoming = [t for t in tournaments if t.start_date > today and t.status not in (TournamentStatus.CANCELLED,)]
    completed = [t for t in tournaments if t.status == TournamentStatus.COMPLETED]

    teams_result = await db.execute(select(func.count(TournamentTeam.id)))
    total_teams = teams_result.scalar() or 0

    rev_ytd = sum(
        float(t.revenue_actual or 0)
        for t in tournaments
        if t.start_date >= year_start
    )

    from collections import Counter
    sport_counts = Counter(t.sport for t in tournaments)
    fmt_counts   = Counter(t.format.value for t in tournaments)

    return TournamentStats(
        total_tournaments=len(tournaments),
        active_tournaments=len(active),
        upcoming_tournaments=len(upcoming),
        completed_tournaments=len(completed),
        total_teams_ytd=total_teams,
        total_revenue_ytd=round(rev_ytd, 2),
        avg_teams_per_event=round(total_teams / len(tournaments), 1) if tournaments else 0.0,
        most_popular_sport=sport_counts.most_common(1)[0][0] if sport_counts else None,
        most_popular_format=fmt_counts.most_common(1)[0][0] if fmt_counts else None,
    )


@router.get("/", response_model=list[TournamentResponse])
async def list_tournaments(
    status:     Optional[TournamentStatus] = Query(None),
    sport:      Optional[str]              = Query(None),
    upcoming:   bool                       = Query(False),
    skip:       int                        = Query(0, ge=0),
    limit:      int                        = Query(50, ge=1, le=200),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(Tournament)
    filters = []
    if status:
        filters.append(Tournament.status == status)
    if sport:
        filters.append(Tournament.sport.ilike(f"%{sport}%"))
    if upcoming:
        filters.append(Tournament.start_date >= date.today())
    if filters:
        query = query.where(and_(*filters))
    query = query.order_by(Tournament.start_date.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    tournaments = result.scalars().all()

    # Fetch team counts in bulk
    counts_result = await db.execute(
        select(TournamentTeam.tournament_id, func.count(TournamentTeam.id))
        .group_by(TournamentTeam.tournament_id)
    )
    count_map = {row[0]: row[1] for row in counts_result.all()}

    return [_to_tournament_response(t, count_map.get(t.id, 0)) for t in tournaments]


@router.post("/", response_model=TournamentResponse, status_code=status.HTTP_201_CREATED)
async def create_tournament(
    req: TournamentCreate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    if req.end_date < req.start_date:
        raise HTTPException(status_code=422, detail="end_date must be >= start_date")
    if req.format in (TournamentFormat.POOL_PLAY_BRACKET, TournamentFormat.POOL_PLAY_ONLY) and not req.pool_count:
        # Auto-assign pool count
        req.pool_count = max(2, req.max_teams // 4)

    tournament = Tournament(
        id=str(uuid.uuid4()),
        name=req.name,
        sport=req.sport,
        format=req.format,
        facility_id=req.facility_id,
        start_date=req.start_date,
        end_date=req.end_date,
        max_teams=req.max_teams,
        pool_count=req.pool_count,
        courts_available=req.courts_available,
        game_duration_mins=req.game_duration_mins,
        break_mins=req.break_mins,
        start_hour=req.start_hour,
        end_hour=req.end_hour,
        entry_fee=req.entry_fee,
        organizer_name=req.organizer_name,
        organizer_email=req.organizer_email,
        notes=req.notes,
        status=TournamentStatus.REGISTRATION_OPEN,
        ai_schedule={},
    )
    db.add(tournament)
    await db.flush()
    return _to_tournament_response(tournament, 0)


@router.get("/{tournament_id}", response_model=TournamentResponse)
async def get_tournament(
    tournament_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    t = await db.get(Tournament, tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found")
    count_result = await db.execute(
        select(func.count(TournamentTeam.id)).where(TournamentTeam.tournament_id == tournament_id)
    )
    count = count_result.scalar() or 0
    return _to_tournament_response(t, count)


@router.patch("/{tournament_id}", response_model=TournamentResponse)
async def update_tournament(
    tournament_id: str,
    req: TournamentUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    t = await db.get(Tournament, tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found")
    for field, value in req.model_dump(exclude_none=True).items():
        setattr(t, field, value)
    await db.flush()
    count_result = await db.execute(
        select(func.count(TournamentTeam.id)).where(TournamentTeam.tournament_id == tournament_id)
    )
    return _to_tournament_response(t, count_result.scalar() or 0)


@router.delete("/{tournament_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_tournament(
    tournament_id: str,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    t = await db.get(Tournament, tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found")
    t.status = TournamentStatus.CANCELLED
    await db.flush()


# ── Teams ─────────────────────────────────────────────────────────────────────

@router.get("/{tournament_id}/teams", response_model=list[TeamResponse])
async def list_teams(
    tournament_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    if not await db.get(Tournament, tournament_id):
        raise HTTPException(status_code=404, detail="Tournament not found")
    result = await db.execute(
        select(TournamentTeam)
        .where(TournamentTeam.tournament_id == tournament_id)
        .order_by(TournamentTeam.seed.asc().nullslast(), TournamentTeam.name)
    )
    return [_to_team_response(t) for t in result.scalars().all()]


@router.post("/{tournament_id}/teams", response_model=TeamResponse, status_code=status.HTTP_201_CREATED)
async def register_team(
    tournament_id: str,
    req: TeamCreate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    t = await db.get(Tournament, tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if t.status == TournamentStatus.CANCELLED:
        raise HTTPException(status_code=422, detail="Cannot register teams for a cancelled tournament")

    # Check capacity
    count_result = await db.execute(
        select(func.count(TournamentTeam.id)).where(TournamentTeam.tournament_id == tournament_id)
    )
    if (count_result.scalar() or 0) >= t.max_teams:
        raise HTTPException(status_code=422, detail=f"Tournament is full ({t.max_teams} teams max)")

    # Check duplicate name
    existing = await db.execute(
        select(TournamentTeam).where(
            and_(TournamentTeam.tournament_id == tournament_id, TournamentTeam.name == req.name)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="A team with this name is already registered")

    team = TournamentTeam(
        id=str(uuid.uuid4()),
        tournament_id=tournament_id,
        name=req.name,
        contact_name=req.contact_name,
        contact_email=req.contact_email,
        seed=req.seed,
    )
    db.add(team)
    await db.flush()
    return _to_team_response(team)


@router.delete("/{tournament_id}/teams/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_team(
    tournament_id: str,
    team_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    team = await db.get(TournamentTeam, team_id)
    if not team or team.tournament_id != tournament_id:
        raise HTTPException(status_code=404, detail="Team not found")
    await db.delete(team)
    await db.flush()


# ── AI Schedule Generation ────────────────────────────────────────────────────

@router.post("/{tournament_id}/generate", response_model=TournamentResponse)
async def generate_schedule(
    tournament_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Core AI endpoint — calls Claude to generate a complete, optimized tournament schedule.

    Claude receives:
      - Tournament config (format, courts, hours, game duration, break time)
      - Full team roster with seeds
      - Constraint requirements (rest windows, court rotation fairness)

    Returns the tournament with has_schedule=True and ai_optimization_notes populated.
    Games are persisted to tournament_games table.
    """
    t = await db.get(Tournament, tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if t.status == TournamentStatus.CANCELLED:
        raise HTTPException(status_code=422, detail="Cannot schedule a cancelled tournament")

    # Load teams
    teams_result = await db.execute(
        select(TournamentTeam)
        .where(TournamentTeam.tournament_id == tournament_id)
        .order_by(TournamentTeam.seed.asc().nullslast(), TournamentTeam.name)
    )
    teams = teams_result.scalars().all()

    if len(teams) < 2:
        raise HTTPException(status_code=422, detail="Tournament requires at least 2 registered teams")

    # Build and send prompt to Claude
    system_prompt, user_prompt = _build_schedule_prompt(t, list(teams))

    try:
        raw = await _claude(system_prompt, user_prompt, max_tokens=6000)
        # Strip any markdown fences if present
        clean = raw.strip()
        if clean.startswith("```"):
            clean = clean.split("```")[1]
            if clean.startswith("json"):
                clean = clean[4:]
        schedule_data = json.loads(clean.strip())
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=500,
            detail=f"AI returned malformed schedule JSON: {e}. Raw: {raw[:200]}"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI schedule generation error: {e}")

    # Persist games to DB
    await _persist_schedule(db, t, schedule_data, list(teams))

    # Update tournament metadata
    t.ai_schedule = schedule_data
    t.ai_optimization_notes = schedule_data.get("optimization_notes", "Schedule generated by AI.")
    t.ai_generated_at = datetime.utcnow()
    t.status = TournamentStatus.SCHEDULED

    await db.flush()

    count_result = await db.execute(
        select(func.count(TournamentTeam.id)).where(TournamentTeam.tournament_id == tournament_id)
    )
    return _to_tournament_response(t, count_result.scalar() or 0)


# ── Schedule & Bracket Views ──────────────────────────────────────────────────

@router.get("/{tournament_id}/schedule", response_model=FullSchedule)
async def get_schedule(
    tournament_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Day-by-day schedule grid. Groups games by date."""
    t = await db.get(Tournament, tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if not t.ai_schedule:
        raise HTTPException(status_code=404, detail="No schedule generated yet. Call /generate first.")

    games_result = await db.execute(
        select(TournamentGame)
        .where(TournamentGame.tournament_id == tournament_id)
        .order_by(TournamentGame.scheduled_start, TournamentGame.court_number)
    )
    games = games_result.scalars().all()
    name_map = await _team_name_map(db, tournament_id)

    # Group by calendar date
    day_map: dict[str, list] = {}
    for g in games:
        day_key = g.scheduled_start.strftime("%Y-%m-%d")
        day_map.setdefault(day_key, []).append(_to_game_response(g, name_map))

    days = [
        ScheduleDay(
            date=day,
            games=game_list,
            courts_used=len({g.court_number for g in game_list}),
            total_games=len(game_list),
        )
        for day, game_list in sorted(day_map.items())
    ]

    return FullSchedule(
        tournament_id=tournament_id,
        tournament_name=t.name,
        format=t.format,
        days=days,
        total_games=len(games),
        ai_notes=t.ai_optimization_notes,
    )


@router.get("/{tournament_id}/bracket", response_model=BracketView)
async def get_bracket(
    tournament_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Bracket structure grouped by round. Used for visual bracket rendering."""
    t = await db.get(Tournament, tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found")

    games_result = await db.execute(
        select(TournamentGame)
        .where(TournamentGame.tournament_id == tournament_id)
        .order_by(TournamentGame.round_number, TournamentGame.game_number)
    )
    games = games_result.scalars().all()
    name_map = await _team_name_map(db, tournament_id)

    round_map: dict[int, dict] = {}
    for g in games:
        if g.round_number not in round_map:
            round_map[g.round_number] = {"name": g.round_name, "games": []}
        round_map[g.round_number]["games"].append(_to_game_response(g, name_map))

    rounds = [
        BracketRound(
            round_name=data["name"],
            round_number=rnum,
            games=data["games"],
        )
        for rnum, data in sorted(round_map.items())
    ]

    return BracketView(
        tournament_id=tournament_id,
        tournament_name=t.name,
        format=t.format,
        rounds=rounds,
    )


# ── Game Score Updates ────────────────────────────────────────────────────────

@router.patch("/{tournament_id}/games/{game_id}", response_model=GameResponse)
async def update_game_score(
    tournament_id: str,
    game_id:       str,
    req:           GameScoreUpdate,
    current_user:  User = Depends(require_role(UserRole.STAFF)),
    db:            AsyncSession = Depends(get_db),
):
    """Record score and mark game complete. Automatically updates team W/L/PF/PA standings."""
    game = await db.get(TournamentGame, game_id)
    if not game or game.tournament_id != tournament_id:
        raise HTTPException(status_code=404, detail="Game not found")

    game.score_a = req.score_a
    game.score_b = req.score_b
    game.status  = req.status
    if req.notes:
        game.notes = req.notes

    # Determine winner
    if req.status == GameStatus.COMPLETED and game.team_a_id and game.team_b_id:
        if req.score_a > req.score_b:
            game.winner_id = game.team_a_id
            winner_id, loser_id = game.team_a_id, game.team_b_id
            wa, wb = 1, 0
        elif req.score_b > req.score_a:
            game.winner_id = game.team_b_id
            winner_id, loser_id = game.team_b_id, game.team_a_id
            wa, wb = 0, 1
        else:
            game.winner_id = None
            winner_id = loser_id = None
            wa = wb = 0

        # Update standings for both teams
        for team_id, pf, pa, wins_delta, losses_delta in [
            (game.team_a_id, req.score_a, req.score_b, wa,     wb    ),
            (game.team_b_id, req.score_b, req.score_a, wb,     wa    ),
        ]:
            team = await db.get(TournamentTeam, team_id)
            if team:
                team.wins         = (team.wins or 0)    + wins_delta
                team.losses       = (team.losses or 0)  + losses_delta
                team.points_for   = (team.points_for or 0)   + pf
                team.points_against = (team.points_against or 0) + pa

        # Mark loser eliminated in single-elim
        t = await db.get(Tournament, tournament_id)
        if t and t.format == TournamentFormat.SINGLE_ELIMINATION and loser_id:
            loser = await db.get(TournamentTeam, loser_id)
            if loser:
                loser.eliminated = True

    await db.flush()
    name_map = await _team_name_map(db, tournament_id)
    return _to_game_response(game, name_map)


# ── Revenue ───────────────────────────────────────────────────────────────────

@router.get("/{tournament_id}/revenue", response_model=RevenueProjection)
async def tournament_revenue(
    tournament_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Revenue projection breakdown. Feeds into grant applications and investor deck."""
    t = await db.get(Tournament, tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found")

    count_result = await db.execute(
        select(func.count(TournamentTeam.id)).where(TournamentTeam.tournament_id == tournament_id)
    )
    n_teams = count_result.scalar() or 0

    entry_rev    = float(t.entry_fee or 0) * n_teams
    concession   = n_teams * 8 * 12.0     # 8 players/team × $12 avg F&B spend
    spectator    = n_teams * 15 * 8.0     # 15 spectators/team × $8 avg spend
    parking      = n_teams * 15 * 5.0     # 15 cars/team × $5 parking
    total_proj   = entry_rev + concession + spectator + parking
    actual       = float(t.revenue_actual) if t.revenue_actual else None
    roi          = round((actual - total_proj) / total_proj * 100, 1) if actual and total_proj > 0 else None

    return RevenueProjection(
        tournament_id=tournament_id,
        tournament_name=t.name,
        entry_fee=float(t.entry_fee or 0),
        registered_teams=n_teams,
        registration_rev=round(entry_rev, 2),
        concession_estimate=round(concession, 2),
        parking_estimate=round(parking, 2),
        spectator_estimate=round(spectator, 2),
        total_projected=round(total_proj, 2),
        total_actual=actual,
        roi_pct=roi,
    )
