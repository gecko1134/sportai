"""
Replay AI — NXS National Complex

The retrospective intelligence module. Claude reviews completed activity
across all domains and generates structured narrative replays:

  Tournament Replay   — game-by-game recap with bracket progression, upsets,
                        standout scores, team performance arcs, and a full
                        narrative written like a sports analyst's post-mortem
  Session Replay      — hour-by-hour reconstruction of any booking day:
                        which courts were busy when, what sports dominated,
                        revenue curve, demand peaks, and dead-time windows
  Revenue Replay      — walks a time period forward in time identifying what
                        drove each revenue spike or dip, category by category
  Event Recap         — post-event debrief: attendance vs. forecast, revenue,
                        economic impact, and lessons for next edition
  Period Highlight Reel — Claude writes a multi-domain narrative summary of
                          any date range across all operational data
  Comparison Replay   — side-by-side AI analysis of two periods or two events
  Facility Replay     — single-surface or single-facility activity timeline
  Sport Replay        — retrospective on a sport across all bookings/events

All replays produce both structured data (for UI rendering) and a Claude-
written narrative (for reports, board packets, grant applications, social).

Endpoints:
  POST /api/replay-ai/tournament/{id}    → full tournament replay narrative
  POST /api/replay-ai/session/{date}     → booking session day replay
  POST /api/replay-ai/revenue            → revenue period replay
  POST /api/replay-ai/event/{id}         → event recap
  POST /api/replay-ai/highlight-reel     → multi-domain highlight reel
  POST /api/replay-ai/compare            → period comparison
  GET  /api/replay-ai/sport/{sport}      → sport activity retrospective
  GET  /api/replay-ai/facility/{id}      → facility timeline replay
  GET  /api/replay-ai/feed               → live activity replay feed (latest 48h)
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, desc
from pydantic import BaseModel, Field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional
import anthropic
import json

from core.database import get_db
from core.auth import require_role, get_current_user
from core.config import settings
from models.user import User, UserRole
from models.domain import (
    Tournament, TournamentStatus, TournamentFormat,
    TournamentGame, GameStatus, TournamentTeam,
    Event, EventCategory,
    Booking, BookingStatus,
    RevenueRecord, RevenueCategory,
    Facility, FacilityType,
    Member, MEMBERSHIP_RATES,
    Sponsor,
    Grant, GrantStatus,
)

router = APIRouter()
claude_client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

NXS_CONTEXT = (
    "NXS National Complex at 704 Kirkus Street, Proctor MN 55810 — "
    "a world-class multi-sport campus including a 171,700 sqft indoor turf dome, "
    "36,100 sqft hardcourt dome, health center, hockey rink, outdoor soccer fields, "
    "campground, 85-unit hotel, and trail connections to the Superior Hiking Trail."
)

OPEN_HOUR  = 6
CLOSE_HOUR = 22

# ── Claude helper ─────────────────────────────────────────────────────────────

async def _claude(system: str, prompt: str, max_tokens: int = 2500) -> str:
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

class ReplayMoment(BaseModel):
    timestamp:    str        # ISO or "Round 2, Game 4" or "14:00"
    event_type:   str        # game_result / booking_peak / revenue_spike / record / upset / milestone
    title:        str
    detail:       str
    value:        Optional[float] = None   # score, revenue, booking count
    significance: str        # low / medium / high / landmark

class TournamentReplay(BaseModel):
    tournament_id:    str
    tournament_name:  str
    sport:            str
    format:           str
    dates:            str
    teams_count:      int
    games_played:     int
    games_completed:  int
    champion:         Optional[str]
    runner_up:        Optional[str]
    highest_score:    Optional[str]    # "Team A 12 – Team B 3"
    closest_game:     Optional[str]    # "Team C 2 – Team D 1 (OT)"
    total_goals:      int
    avg_margin:       float
    upset_count:      int
    revenue_actual:   Optional[float]
    rounds:           list[dict]       # [{round_name, games: [{...}]}]
    moments:          list[ReplayMoment]
    ai_narrative:     str
    generated_at:     datetime

class HourlyBeat(BaseModel):
    hour:         int
    label:        str
    bookings:     int
    revenue:      float
    sports:       list[str]
    peak:         bool
    annotation:   Optional[str]   # AI-generated note for significant hours

class SessionReplay(BaseModel):
    date:              str
    day_of_week:       str
    total_bookings:    int
    confirmed:         int
    cancelled:         int
    waitlisted:        int
    total_revenue:     float
    peak_hour:         int
    dead_hours:        int
    top_sport:         Optional[str]
    top_facility:      Optional[str]
    timeline:          list[HourlyBeat]
    moments:           list[ReplayMoment]
    ai_narrative:      str
    generated_at:      datetime

class RevenueBeat(BaseModel):
    date:     str
    total:    float
    delta:    float          # vs. prior period same day
    category_breakdown: dict
    driver:   str            # AI label for what drove this day
    anomaly:  bool

class RevenueReplay(BaseModel):
    period_start:      str
    period_end:        str
    total_revenue:     float
    daily_avg:         float
    best_day:          str
    best_day_revenue:  float
    worst_day:         str
    worst_day_revenue: float
    top_category:      str
    category_totals:   dict
    trajectory:        str    # rising / falling / stable / volatile
    beats:             list[RevenueBeat]
    moments:           list[ReplayMoment]
    ai_narrative:      str
    generated_at:      datetime

class EventRecap(BaseModel):
    event_id:           str
    event_name:         str
    sport:              str
    category:           str
    dates:              str
    expected_attendance: Optional[int]
    actual_attendance:  Optional[int]
    attendance_delta:   Optional[int]
    attendance_pct:     Optional[float]
    revenue_actual:     float
    economic_impact:    float     # using $180/visitor/day tourism multiplier
    moments:            list[ReplayMoment]
    ai_narrative:       str
    lessons_learned:    list[str]
    next_edition_rec:   list[str]
    generated_at:       datetime

class HighlightReel(BaseModel):
    period_start:    str
    period_end:      str
    title:           str
    subtitle:        str
    chapters:        list[dict]    # [{chapter, headline, body, data}]
    top_moments:     list[ReplayMoment]
    closing_line:    str
    generated_at:    datetime

class PeriodSnapshot(BaseModel):
    period:          str
    revenue:         float
    bookings:        int
    events:          int
    new_members:     int
    top_sport:       Optional[str]
    top_category:    Optional[str]

class ComparisonReplay(BaseModel):
    period_a:        PeriodSnapshot
    period_b:        PeriodSnapshot
    revenue_delta:   float
    revenue_delta_pct: float
    booking_delta:   int
    ai_analysis:     str
    winner:          str    # "period_a" / "period_b" / "tie"
    key_differences: list[str]
    generated_at:    datetime

class SportReplay(BaseModel):
    sport:           str
    period:          str
    total_bookings:  int
    total_hours:     float
    total_revenue:   float
    unique_teams:    int
    avg_booking_len: float
    peak_day:        Optional[str]
    peak_hour:       int
    court_preference: Optional[str]
    yoy_trend:       Optional[str]
    ai_narrative:    str
    generated_at:    datetime

class FacilityTimeline(BaseModel):
    facility_id:     str
    facility_name:   str
    period:          str
    total_bookings:  int
    utilization:     float
    revenue:         float
    top_sport:       Optional[str]
    busiest_day:     Optional[str]
    quietest_day:    Optional[str]
    beats:           list[dict]
    ai_narrative:    str
    generated_at:    datetime

class FeedItem(BaseModel):
    id:          str
    timestamp:   datetime
    domain:      str    # booking / tournament / event / revenue / member
    event_type:  str
    title:       str
    detail:      str
    value:       Optional[float]
    icon:        str    # emoji

class RevenueReplayRequest(BaseModel):
    start_date:  date
    end_date:    date

class HighlightReelRequest(BaseModel):
    start_date:  date
    end_date:    date
    title:       Optional[str] = None
    focus:       Optional[str] = None   # revenue / tournaments / membership / all

class CompareRequest(BaseModel):
    period_a_start: date
    period_a_end:   date
    period_b_start: date
    period_b_end:   date

# ── Data helpers ──────────────────────────────────────────────────────────────

async def _team_names(db: AsyncSession, tournament_id: str) -> dict:
    r = await db.execute(select(TournamentTeam).where(TournamentTeam.tournament_id == tournament_id))
    return {t.id: t.name for t in r.scalars().all()}

async def _period_snapshot(db: AsyncSession, start: date, end: date, label: str) -> PeriodSnapshot:
    rev_r = await db.execute(
        select(func.coalesce(func.sum(RevenueRecord.amount), 0))
        .where(and_(RevenueRecord.date >= start, RevenueRecord.date <= end))
    )
    bk_r = await db.execute(
        select(func.count(Booking.id))
        .where(and_(Booking.booking_date >= start, Booking.booking_date <= end,
                    Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED])))
    )
    ev_r = await db.execute(
        select(func.count(Event.id))
        .where(and_(Event.start_date >= start, Event.start_date <= end))
    )
    mbr_r = await db.execute(
        select(func.count(Member.id))
        .where(and_(Member.join_date >= start, Member.join_date <= end))
    )
    sport_r = await db.execute(
        select(Booking.sport_type, func.count(Booking.id))
        .where(and_(Booking.booking_date >= start, Booking.booking_date <= end))
        .group_by(Booking.sport_type).order_by(func.count(Booking.id).desc()).limit(1)
    )
    sport_row = sport_r.one_or_none()
    cat_r = await db.execute(
        select(RevenueRecord.category, func.sum(RevenueRecord.amount))
        .where(and_(RevenueRecord.date >= start, RevenueRecord.date <= end))
        .group_by(RevenueRecord.category).order_by(func.sum(RevenueRecord.amount).desc()).limit(1)
    )
    cat_row = cat_r.one_or_none()
    return PeriodSnapshot(
        period=label,
        revenue=round(float(rev_r.scalar() or 0), 2),
        bookings=bk_r.scalar() or 0,
        events=ev_r.scalar() or 0,
        new_members=mbr_r.scalar() or 0,
        top_sport=sport_row[0] if sport_row else None,
        top_category=cat_row[0].value if cat_row else None,
    )

# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/tournament/{tournament_id}", response_model=TournamentReplay)
async def tournament_replay(
    tournament_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Full AI tournament replay. Claude reviews every completed game and writes
    a narrative recap covering bracket progression, upsets, standout moments,
    team arcs, and a final champion analysis. Suitable for social media,
    board reports, and grant applications showing community impact.
    """
    t = await db.get(Tournament, tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found")

    # Load all games
    games_r = await db.execute(
        select(TournamentGame)
        .where(TournamentGame.tournament_id == tournament_id)
        .order_by(TournamentGame.round_number, TournamentGame.game_number)
    )
    games = games_r.scalars().all()
    names = await _team_names(db, tournament_id)

    # Load teams for standings
    teams_r = await db.execute(
        select(TournamentTeam).where(TournamentTeam.tournament_id == tournament_id)
    )
    teams = teams_r.scalars().all()

    completed = [g for g in games if g.status == GameStatus.COMPLETED]
    games_played = len(completed)

    # Compute stats
    total_goals = 0
    margins = []
    highest_score_game = None
    closest_game = None
    upset_count = 0
    champion = None
    runner_up = None

    for g in completed:
        if g.score_a is None or g.score_b is None:
            continue
        total = g.score_a + g.score_b
        total_goals += total
        margin = abs(g.score_a - g.score_b)
        margins.append(margin)

        if highest_score_game is None or total > (highest_score_game[0] + highest_score_game[1]):
            highest_score_game = (g.score_a, g.score_b, g.team_a_id, g.team_b_id, g.round_name)
        if closest_game is None or margin < abs(closest_game[0] - closest_game[1]):
            closest_game = (g.score_a, g.score_b, g.team_a_id, g.team_b_id, g.round_name)

        # Simple upset detection: lower-seeded team wins
        if g.winner_id:
            team_a = next((t for t in teams if t.id == g.team_a_id), None)
            team_b = next((t for t in teams if t.id == g.team_b_id), None)
            if team_a and team_b and team_a.seed and team_b.seed:
                winner_seed = team_a.seed if g.winner_id == g.team_a_id else team_b.seed
                loser_seed  = team_b.seed if g.winner_id == g.team_a_id else team_a.seed
                if winner_seed > loser_seed:
                    upset_count += 1

    # Find champion (highest wins, not eliminated)
    remaining = [t for t in teams if not t.eliminated and t.wins > 0]
    if remaining:
        champion_team = max(remaining, key=lambda t: (t.wins, -(t.losses)))
        champion = champion_team.name
        # Runner-up: second best
        others = [t for t in remaining if t.id != champion_team.id]
        if others:
            runner_up = max(others, key=lambda t: (t.wins, -(t.losses))).name

    # Build structured round data
    rounds_map = {}
    for g in games:
        if g.round_name not in rounds_map:
            rounds_map[g.round_name] = {"round_name": g.round_name, "round_number": g.round_number, "games": []}
        team_a = names.get(g.team_a_id, "TBD") if g.team_a_id else "TBD"
        team_b = names.get(g.team_b_id, "TBD") if g.team_b_id else "TBD"
        winner = names.get(g.winner_id, None) if g.winner_id else None
        rounds_map[g.round_name]["games"].append({
            "game_number": g.game_number,
            "court": g.court_number,
            "time": g.scheduled_start.strftime("%H:%M"),
            "team_a": team_a,
            "team_b": team_b,
            "score": f"{g.score_a}–{g.score_b}" if g.score_a is not None else "—",
            "winner": winner,
            "status": g.status.value,
        })

    rounds = sorted(rounds_map.values(), key=lambda r: r["round_number"])

    # Build moments
    moments = []
    if highest_score_game:
        ta = names.get(highest_score_game[2], "Team A")
        tb = names.get(highest_score_game[3], "Team B")
        moments.append(ReplayMoment(
            timestamp=highest_score_game[4], event_type="record",
            title="Highest-Scoring Game",
            detail=f"{ta} {highest_score_game[0]} – {tb} {highest_score_game[1]}",
            value=float(highest_score_game[0] + highest_score_game[1]),
            significance="high",
        ))
    if closest_game:
        ta = names.get(closest_game[2], "Team A")
        tb = names.get(closest_game[3], "Team B")
        moments.append(ReplayMoment(
            timestamp=closest_game[4], event_type="game_result",
            title="Closest Match",
            detail=f"{ta} {closest_game[0]} – {tb} {closest_game[1]}",
            value=float(abs(closest_game[0] - closest_game[1])),
            significance="high",
        ))
    if upset_count > 0:
        moments.append(ReplayMoment(
            timestamp="Tournament", event_type="upset",
            title=f"{upset_count} Upset{'s' if upset_count>1 else ''}",
            detail=f"Lower-seeded teams won {upset_count} games",
            value=float(upset_count), significance="medium",
        ))
    if champion:
        moments.append(ReplayMoment(
            timestamp="Final", event_type="milestone",
            title=f"🏆 Champion: {champion}",
            detail=f"{champion} takes the {t.name} title",
            significance="landmark",
        ))

    # Build Claude prompt
    game_log = []
    for g in completed:
        if g.score_a is None:
            continue
        ta = names.get(g.team_a_id, "TBD")
        tb = names.get(g.team_b_id, "TBD")
        winner = names.get(g.winner_id, None) if g.winner_id else "Draw"
        game_log.append(f"{g.round_name} | Ct{g.court_number} | {ta} {g.score_a}–{g.score_b} {tb} → {winner}")

    team_standings = [
        {"team": t.name, "wins": t.wins, "losses": t.losses, "pts_for": t.points_for,
         "pts_against": t.points_against, "seed": t.seed}
        for t in sorted(teams, key=lambda t: (-(t.wins), t.losses))
    ]

    system = (
        f"You are a sports analyst covering tournaments at {NXS_CONTEXT} "
        "Write an engaging, insightful post-tournament narrative recap in 4-6 paragraphs. "
        "Cover: opening context, pool/bracket progression, key turning points, standout performances, "
        "upset analysis (if any), championship game, and a closing reflection on the tournament's impact. "
        "Write with energy — like a sports journalist. Be specific about scores and team names. "
        "No JSON, no headers, pure narrative prose."
    )
    prompt = (
        f"Tournament: {t.name} | Sport: {t.sport} | Format: {t.format.value}\n"
        f"Dates: {t.start_date} – {t.end_date} | Teams: {len(teams)} | Courts: {t.courts_available}\n"
        f"Champion: {champion or 'TBD'} | Runner-up: {runner_up or 'TBD'}\n"
        f"Games played: {games_played} | Total goals: {total_goals} | Upsets: {upset_count}\n\n"
        f"Full game log:\n" + "\n".join(game_log) + "\n\n"
        f"Final standings:\n{json.dumps(team_standings, indent=2)}"
    )

    try:
        narrative = await _claude(system, prompt, max_tokens=1500)
    except Exception as e:
        narrative = f"Replay narrative unavailable: {e}"

    hs_str = None
    if highest_score_game:
        ta = names.get(highest_score_game[2], "Team A")
        tb = names.get(highest_score_game[3], "Team B")
        hs_str = f"{ta} {highest_score_game[0]} – {tb} {highest_score_game[1]}"

    cl_str = None
    if closest_game:
        ta = names.get(closest_game[2], "Team A")
        tb = names.get(closest_game[3], "Team B")
        cl_str = f"{ta} {closest_game[0]} – {tb} {closest_game[1]}"

    return TournamentReplay(
        tournament_id=tournament_id,
        tournament_name=t.name,
        sport=t.sport,
        format=t.format.value,
        dates=f"{t.start_date} – {t.end_date}",
        teams_count=len(teams),
        games_played=games_played,
        games_completed=games_played,
        champion=champion,
        runner_up=runner_up,
        highest_score=hs_str,
        closest_game=cl_str,
        total_goals=total_goals,
        avg_margin=round(sum(margins)/len(margins), 1) if margins else 0.0,
        upset_count=upset_count,
        revenue_actual=float(t.revenue_actual or 0) or None,
        rounds=rounds,
        moments=moments,
        ai_narrative=narrative.strip(),
        generated_at=datetime.utcnow(),
    )


@router.post("/session/{target_date}", response_model=SessionReplay)
async def session_replay(
    target_date: date,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Hour-by-hour replay of a booking day. Claude narrates the arc — morning
    warmup, midday rhythm, peak compression, evening rush — like a time-lapse
    of the facility's heartbeat.
    """
    bookings_r = await db.execute(
        select(Booking).where(Booking.booking_date == target_date)
    )
    bookings = bookings_r.scalars().all()

    confirmed   = [b for b in bookings if b.status in (BookingStatus.CONFIRMED, BookingStatus.COMPLETED)]
    cancelled   = [b for b in bookings if b.status == BookingStatus.CANCELLED]
    waitlisted  = [b for b in bookings if b.status == BookingStatus.WAITLIST]

    # Hourly breakdown
    hour_data: dict[int, dict] = {h: {"count": 0, "revenue": 0.0, "sports": set()} for h in range(OPEN_HOUR, CLOSE_HOUR)}
    for b in confirmed:
        h = b.start_time.hour
        slots = b.duration_mins // 60
        for i in range(slots):
            hh = h + i
            if OPEN_HOUR <= hh < CLOSE_HOUR:
                hour_data[hh]["count"]   += 1
                hour_data[hh]["revenue"] += float(b.final_price) / max(slots, 1)
                hour_data[hh]["sports"].add(b.sport_type)

    total_rev = sum(b.final_price for b in confirmed)
    peak_hour = max(hour_data, key=lambda h: hour_data[h]["count"])
    dead_hours = sum(1 for h in hour_data.values() if h["count"] == 0)

    from collections import Counter
    sport_counts = Counter(b.sport_type for b in confirmed)
    fac_counts   = Counter(b.facility_id for b in confirmed)
    top_sport  = sport_counts.most_common(1)[0][0] if sport_counts else None
    top_fac_id = fac_counts.most_common(1)[0][0] if fac_counts else None

    # Get facility name
    top_fac_name = None
    if top_fac_id:
        fac = await db.get(Facility, top_fac_id)
        top_fac_name = fac.name if fac else top_fac_id

    PEAK_HOURS = set(range(17, 22))
    timeline = [
        HourlyBeat(
            hour=h, label=f"{h:02d}:00",
            bookings=hour_data[h]["count"],
            revenue=round(hour_data[h]["revenue"], 2),
            sports=list(hour_data[h]["sports"]),
            peak=h in PEAK_HOURS,
            annotation=None,
        )
        for h in range(OPEN_HOUR, CLOSE_HOUR)
    ]

    # Key moments
    moments = []
    if confirmed:
        moments.append(ReplayMoment(
            timestamp=f"{confirmed[0].start_time.strftime('%H:%M')}",
            event_type="booking_peak",
            title="First Booking",
            detail=f"{confirmed[0].sport_type} · {float(confirmed[0].final_price):.0f}",
            significance="low",
        ))
    if peak_hour:
        moments.append(ReplayMoment(
            timestamp=f"{peak_hour:02d}:00",
            event_type="booking_peak",
            title=f"Peak Hour — {hour_data[peak_hour]['count']} bookings",
            detail=f"{', '.join(list(hour_data[peak_hour]['sports'])[:3])}",
            value=float(hour_data[peak_hour]["count"]),
            significance="high",
        ))
    if float(total_rev) > 0:
        moments.append(ReplayMoment(
            timestamp="End of day",
            event_type="revenue_spike",
            title="Daily Revenue",
            detail=f"${float(total_rev):,.0f} across {len(confirmed)} bookings",
            value=float(total_rev),
            significance="medium" if float(total_rev) > 2000 else "low",
        ))

    hour_log = [
        f"{h:02d}:00 — {hour_data[h]['count']} bookings, ${hour_data[h]['revenue']:.0f}, sports: {', '.join(list(hour_data[h]['sports'])) or 'none'}"
        for h in range(OPEN_HOUR, CLOSE_HOUR)
    ]

    system = (
        f"You are a facility analytics AI for {NXS_CONTEXT} "
        "Write a 3-paragraph session recap for a booking day. "
        "Cover the morning (quiet start, who books early), midday rhythm, "
        "evening peak (what drove it), and any notable patterns. "
        "Write like an operations report — concise, observational, data-driven. No JSON."
    )
    prompt = (
        f"Date: {target_date.strftime('%A, %B %d, %Y')}\n"
        f"Total bookings: {len(confirmed)} confirmed, {len(cancelled)} cancelled, {len(waitlisted)} waitlisted\n"
        f"Total revenue: ${float(total_rev):,.0f}\n"
        f"Peak hour: {peak_hour}:00 ({hour_data[peak_hour]['count']} bookings)\n"
        f"Dead hours (no bookings): {dead_hours}\n"
        f"Top sport: {top_sport}\n\n"
        f"Hourly breakdown:\n" + "\n".join(hour_log)
    )

    try:
        narrative = await _claude(system, prompt, max_tokens=600)
    except Exception as e:
        narrative = f"Session narrative unavailable: {e}"

    return SessionReplay(
        date=str(target_date),
        day_of_week=target_date.strftime("%A"),
        total_bookings=len(bookings),
        confirmed=len(confirmed),
        cancelled=len(cancelled),
        waitlisted=len(waitlisted),
        total_revenue=round(float(total_rev), 2),
        peak_hour=peak_hour,
        dead_hours=dead_hours,
        top_sport=top_sport,
        top_facility=top_fac_name,
        timeline=timeline,
        moments=moments,
        ai_narrative=narrative.strip(),
        generated_at=datetime.utcnow(),
    )


@router.post("/revenue", response_model=RevenueReplay)
async def revenue_replay(
    req: RevenueReplayRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Revenue period replay. Claude walks the time period forward day by day,
    identifying what drove each spike or dip and writing an analyst's
    retrospective on the revenue story.
    """
    days = (req.end_date - req.start_date).days + 1

    # Daily revenue with category breakdown
    rev_r = await db.execute(
        select(
            RevenueRecord.date,
            RevenueRecord.category,
            func.sum(RevenueRecord.amount).label("amount"),
        )
        .where(and_(RevenueRecord.date >= req.start_date, RevenueRecord.date <= req.end_date))
        .group_by(RevenueRecord.date, RevenueRecord.category)
        .order_by(RevenueRecord.date)
    )
    rows = rev_r.all()

    # Build day map
    day_map: dict[str, dict] = {}
    for r in rows:
        ds = str(r[0])
        if ds not in day_map:
            day_map[ds] = {"total": 0.0, "categories": {}}
        day_map[ds]["total"] += float(r[2])
        day_map[ds]["categories"][r[1].value] = round(float(r[2]), 2)

    totals_by_cat: dict[str, float] = {}
    for day in day_map.values():
        for cat, amt in day["categories"].items():
            totals_by_cat[cat] = totals_by_cat.get(cat, 0) + amt

    total_rev = sum(d["total"] for d in day_map.values())
    day_totals = {ds: d["total"] for ds, d in day_map.items()}
    best_day  = max(day_totals, key=day_totals.get) if day_totals else str(req.start_date)
    worst_day = min(day_totals, key=day_totals.get) if day_totals else str(req.start_date)

    # Trajectory: compare first half to second half
    sorted_days = sorted(day_map.items(), key=lambda x: x[0])
    mid = len(sorted_days) // 2
    first_half  = sum(d["total"] for _, d in sorted_days[:mid])
    second_half = sum(d["total"] for _, d in sorted_days[mid:])
    if second_half > first_half * 1.1:
        trajectory = "rising"
    elif second_half < first_half * 0.9:
        trajectory = "falling"
    elif max(d["total"] for _, d in sorted_days) > (total_rev / max(days, 1)) * 2:
        trajectory = "volatile"
    else:
        trajectory = "stable"

    top_category = max(totals_by_cat, key=totals_by_cat.get) if totals_by_cat else "none"

    # Beats with driver labels
    avg_day = total_rev / max(days, 1)
    beats = []
    for ds, d in sorted_days:
        delta = d["total"] - avg_day
        anomaly = abs(delta) > avg_day * 0.5
        driver_cat = max(d["categories"], key=d["categories"].get) if d["categories"] else "misc"
        driver = f"{driver_cat.replace('_', ' ').title()} day" if not anomaly else \
                 f"High {driver_cat.replace('_', ' ')} revenue" if delta > 0 else "Low activity day"
        beats.append(RevenueBeat(
            date=ds, total=round(d["total"], 2), delta=round(delta, 2),
            category_breakdown=d["categories"], driver=driver, anomaly=anomaly,
        ))

    # Key moments
    moments = []
    if day_totals:
        moments.append(ReplayMoment(
            timestamp=best_day, event_type="revenue_spike",
            title=f"Best Day — ${day_map[best_day]['total']:,.0f}",
            detail=f"Top category: {max(day_map[best_day]['categories'], key=day_map[best_day]['categories'].get).replace('_',' ').title() if day_map[best_day]['categories'] else 'mixed'}",
            value=day_map[best_day]["total"], significance="landmark",
        ))
        if top_category:
            moments.append(ReplayMoment(
                timestamp="Period",
                event_type="revenue_spike" if totals_by_cat.get(top_category, 0) > total_rev * 0.3 else "milestone",
                title=f"Top Revenue Stream: {top_category.replace('_', ' ').title()}",
                detail=f"${totals_by_cat.get(top_category, 0):,.0f} — {round(totals_by_cat.get(top_category, 0)/max(total_rev, 1)*100, 0):.0f}% of total",
                value=totals_by_cat.get(top_category, 0), significance="high",
            ))

    # Claude narrative
    daily_log = [f"{b.date}: ${b.total:,.0f} ({b.driver})" for b in beats[:20]]
    system = (
        f"You are a financial analyst for {NXS_CONTEXT} "
        "Write a 3-4 paragraph revenue retrospective for the period. "
        "Identify what drove the top days, explain any anomalies, describe the trajectory, "
        "and close with what this period reveals about the facility's revenue health. "
        "Be analytical and specific. Reference actual numbers. No JSON."
    )
    prompt = (
        f"Period: {req.start_date} to {req.end_date} ({days} days)\n"
        f"Total revenue: ${total_rev:,.0f} | Daily avg: ${avg_day:,.0f}\n"
        f"Best day: {best_day} (${day_map.get(best_day, {}).get('total', 0):,.0f})\n"
        f"Trajectory: {trajectory} | Top category: {top_category}\n"
        f"Category totals: {json.dumps({k: round(v, 0) for k, v in totals_by_cat.items()})}\n\n"
        f"Daily log:\n" + "\n".join(daily_log)
    )
    try:
        narrative = await _claude(system, prompt, max_tokens=700)
    except Exception as e:
        narrative = f"Revenue narrative unavailable: {e}"

    return RevenueReplay(
        period_start=str(req.start_date),
        period_end=str(req.end_date),
        total_revenue=round(total_rev, 2),
        daily_avg=round(avg_day, 2),
        best_day=best_day,
        best_day_revenue=round(day_map.get(best_day, {}).get("total", 0), 2),
        worst_day=worst_day,
        worst_day_revenue=round(day_map.get(worst_day, {}).get("total", 0), 2),
        top_category=top_category,
        category_totals={k: round(v, 2) for k, v in totals_by_cat.items()},
        trajectory=trajectory,
        beats=beats,
        moments=moments,
        ai_narrative=narrative.strip(),
        generated_at=datetime.utcnow(),
    )


@router.post("/event/{event_id}", response_model=EventRecap)
async def event_recap(
    event_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Post-event recap with attendance analysis, revenue, economic impact, and lessons."""
    e = await db.get(Event, event_id)
    if not e:
        raise HTTPException(status_code=404, detail="Event not found")

    att_delta = (e.actual_attendance or 0) - (e.expected_attendance or 0) if e.expected_attendance else None
    att_pct   = round((e.actual_attendance or 0) / e.expected_attendance * 100, 1) if e.expected_attendance else None
    rev       = float(e.revenue or 0)

    # Tourism economic impact
    out_of_town = (e.actual_attendance or 0) * 0.35
    visitor_days = out_of_town * 1.8
    eco_impact = visitor_days * 180.0 + rev

    moments = []
    if att_delta is not None:
        moments.append(ReplayMoment(
            timestamp=str(e.start_date), event_type="milestone",
            title=f"Attendance: {e.actual_attendance:,}" if e.actual_attendance else "Attendance recorded",
            detail=f"{'Exceeded' if att_delta >= 0 else 'Missed'} forecast by {abs(att_delta):,}",
            value=float(e.actual_attendance or 0),
            significance="high" if abs(att_delta or 0) > 100 else "medium",
        ))
    if rev > 0:
        moments.append(ReplayMoment(
            timestamp=str(e.end_date), event_type="revenue_spike",
            title=f"Revenue: ${rev:,.0f}",
            detail=f"Economic impact: ${eco_impact:,.0f} total (incl. visitor spend)",
            value=rev, significance="high" if rev > 10000 else "medium",
        ))

    system = (
        f"You are an event analytics AI for {NXS_CONTEXT} "
        "Write an event recap in 3 paragraphs: (1) event overview and attendance, "
        "(2) revenue and economic impact, (3) lessons learned and recommendations. "
        "Be specific with numbers. Tone: professional post-event report. "
        "Return ONLY valid JSON: "
        '{"narrative": "string", "lessons_learned": ["string"], "next_edition_rec": ["string"]}. No preamble.'
    )
    prompt = (
        f"Event: {e.name} | Sport: {e.sport} | Category: {e.category.value}\n"
        f"Dates: {e.start_date} to {e.end_date}\n"
        f"Expected attendance: {e.expected_attendance} | Actual: {e.actual_attendance}\n"
        f"Revenue: ${rev:,.0f} | Economic impact: ${eco_impact:,.0f}\n"
        f"Organizer: {e.organizer or 'NXS Staff'}\n"
        f"Notes: {e.notes or 'None'}"
    )
    try:
        raw  = await _claude(system, prompt, max_tokens=800)
        data = _parse_json(raw)
        narrative = data.get("narrative", "Event recap generated.")
        lessons   = data.get("lessons_learned", [])
        next_rec  = data.get("next_edition_rec", [])
    except Exception as ex:
        narrative = f"Event recap for {e.name}."
        lessons   = []
        next_rec  = []

    return EventRecap(
        event_id=event_id,
        event_name=e.name,
        sport=e.sport,
        category=e.category.value,
        dates=f"{e.start_date} – {e.end_date}",
        expected_attendance=e.expected_attendance,
        actual_attendance=e.actual_attendance,
        attendance_delta=att_delta,
        attendance_pct=att_pct,
        revenue_actual=rev,
        economic_impact=round(eco_impact, 2),
        moments=moments,
        ai_narrative=narrative.strip(),
        lessons_learned=lessons,
        next_edition_rec=next_rec,
        generated_at=datetime.utcnow(),
    )


@router.post("/highlight-reel", response_model=HighlightReel)
async def highlight_reel(
    req: HighlightReelRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Multi-domain highlight reel. Claude writes a compelling chapter-by-chapter
    narrative of what happened at NXS during a time period — revenue story,
    tournament results, membership milestones, and operational highlights.
    Suitable for board presentations, grant reports, and social campaigns.
    """
    snap = await _period_snapshot(db, req.start_date, req.end_date, "Period")

    # Pull tournament results
    t_r = await db.execute(
        select(Tournament).where(and_(
            Tournament.start_date >= req.start_date,
            Tournament.end_date   <= req.end_date,
        ))
    )
    tournaments = t_r.scalars().all()

    # Events
    e_r = await db.execute(
        select(Event).where(and_(
            Event.start_date >= req.start_date, Event.start_date <= req.end_date
        ))
    )
    events = e_r.scalars().all()

    # Grants awarded
    g_r = await db.execute(
        select(Grant).where(and_(
            Grant.status == GrantStatus.AWARDED,
            Grant.deadline >= req.start_date, Grant.deadline <= req.end_date,
        ))
    )
    grants = g_r.scalars().all()

    # New members
    m_r = await db.execute(
        select(func.count(Member.id)).where(and_(
            Member.join_date >= req.start_date, Member.join_date <= req.end_date
        ))
    )
    new_members = m_r.scalar() or 0

    context = {
        "period": f"{req.start_date} to {req.end_date}",
        "revenue": snap.revenue,
        "bookings": snap.bookings,
        "new_members": new_members,
        "tournaments": [{"name": t.name, "sport": t.sport, "teams": t.max_teams, "revenue": float(t.revenue_actual or 0)} for t in tournaments],
        "events":      [{"name": e.name, "sport": e.sport, "attendance": e.actual_attendance, "revenue": float(e.revenue or 0)} for e in events],
        "grants_awarded": [{"name": g.name, "funder": g.funder, "amount": float(g.amount_awarded or 0)} for g in grants],
    }

    system = (
        f"You are a storytelling AI for {NXS_CONTEXT} "
        "Create an exciting highlight reel narrative for a time period. "
        "Return ONLY valid JSON: "
        '{"title": "string (punchy headline)", "subtitle": "string", '
        '"chapters": [{"chapter": "Chapter N", "headline": "string", "body": "2-3 sentences", "emoji": "string"}], '
        '"top_moments": [{"title": "string", "detail": "string", "significance": "high|medium|landmark"}], '
        '"closing_line": "one powerful closing sentence"}. '
        "Make it energetic — suitable for a board presentation or grant report. No preamble."
    )
    prompt = (
        f"Period: {req.start_date.strftime('%B %d')} – {req.end_date.strftime('%B %d, %Y')}\n"
        f"Focus: {req.focus or 'all domains'}\n"
        f"Custom title: {req.title or 'auto-generate'}\n\n"
        f"Data:\n{json.dumps(context, indent=2)}"
    )
    try:
        raw  = await _claude(system, prompt, max_tokens=1200)
        data = _parse_json(raw)
    except Exception:
        data = {
            "title": f"NXS Highlights: {req.start_date.strftime('%b %d')} – {req.end_date.strftime('%b %d, %Y')}",
            "subtitle": "Period summary",
            "chapters": [{"chapter": "Chapter 1", "headline": "Strong Period", "body": f"${snap.revenue:,.0f} revenue across {snap.bookings} bookings.", "emoji": "🏆"}],
            "top_moments": [],
            "closing_line": "NXS continues to deliver excellence for the region.",
        }

    top_moments = [
        ReplayMoment(timestamp="Period", event_type="milestone",
            title=m.get("title", ""), detail=m.get("detail", ""),
            significance=m.get("significance", "medium"))
        for m in data.get("top_moments", [])
    ]

    return HighlightReel(
        period_start=str(req.start_date),
        period_end=str(req.end_date),
        title=data.get("title", req.title or "NXS Highlight Reel"),
        subtitle=data.get("subtitle", ""),
        chapters=data.get("chapters", []),
        top_moments=top_moments,
        closing_line=data.get("closing_line", ""),
        generated_at=datetime.utcnow(),
    )


@router.post("/compare", response_model=ComparisonReplay)
async def compare_periods(
    req: CompareRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Side-by-side AI comparison of two periods."""
    a = await _period_snapshot(db, req.period_a_start, req.period_a_end,
                               f"{req.period_a_start} – {req.period_a_end}")
    b = await _period_snapshot(db, req.period_b_start, req.period_b_end,
                               f"{req.period_b_start} – {req.period_b_end}")

    rev_delta     = b.revenue - a.revenue
    rev_delta_pct = round(rev_delta / max(a.revenue, 1) * 100, 1)
    bk_delta      = b.bookings - a.bookings
    winner        = "period_b" if rev_delta > a.revenue * 0.05 else ("period_a" if rev_delta < -a.revenue * 0.05 else "tie")

    system = (
        f"You are a business analytics AI for {NXS_CONTEXT} "
        "Compare two time periods and return ONLY valid JSON: "
        '{"analysis": "2-3 sentence comparison", "key_differences": ["string", "string", "string"]}. '
        "Be specific, data-driven, and actionable. No preamble."
    )
    prompt = (
        f"Period A ({a.period}): revenue=${a.revenue:,.0f}, bookings={a.bookings}, members={a.new_members}\n"
        f"Period B ({b.period}): revenue=${b.revenue:,.0f}, bookings={b.bookings}, members={b.new_members}\n"
        f"Revenue delta: {'+' if rev_delta >= 0 else ''}{rev_delta_pct:.1f}%"
    )
    try:
        raw  = await _claude(system, prompt, max_tokens=400)
        data = _parse_json(raw)
        analysis = data.get("analysis", "")
        diffs     = data.get("key_differences", [])
    except Exception:
        analysis = "Comparison complete."
        diffs    = []

    return ComparisonReplay(
        period_a=a, period_b=b,
        revenue_delta=round(rev_delta, 2),
        revenue_delta_pct=rev_delta_pct,
        booking_delta=bk_delta,
        ai_analysis=analysis,
        winner=winner,
        key_differences=diffs,
        generated_at=datetime.utcnow(),
    )


@router.get("/sport/{sport}", response_model=SportReplay)
async def sport_replay(
    sport:  str,
    days:   int = Query(90, ge=7, le=365),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Sport-specific activity retrospective across all bookings."""
    cutoff = date.today() - timedelta(days=days)
    r = await db.execute(
        select(Booking).where(and_(
            Booking.sport_type.ilike(f"%{sport}%"),
            Booking.booking_date >= cutoff,
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
        ))
    )
    bookings = r.scalars().all()

    if not bookings:
        raise HTTPException(status_code=404, detail=f"No bookings found for sport '{sport}' in last {days} days")

    total_mins = sum(b.duration_mins for b in bookings)
    total_rev  = sum(float(b.final_price) for b in bookings)
    from collections import Counter
    hour_c = Counter(b.start_time.hour for b in bookings)
    day_c  = Counter(str(b.booking_date) for b in bookings)
    fac_c  = Counter(b.facility_id for b in bookings)
    peak_h = max(hour_c, key=hour_c.get)
    peak_d = max(day_c, key=day_c.get)
    top_fac_id = max(fac_c, key=fac_c.get)
    fac = await db.get(Facility, top_fac_id)
    unique_members = len(set(b.member_id for b in bookings))

    system = (
        f"You are a sports analytics AI for {NXS_CONTEXT} "
        "Write a 2-paragraph retrospective on a sport's activity at the facility. "
        "Cover demand patterns, peak times, revenue contribution, and one recommendation. "
        "Be specific. No JSON."
    )
    prompt = (
        f"Sport: {sport}\nPeriod: last {days} days\n"
        f"Total bookings: {len(bookings)} | Unique members: {unique_members}\n"
        f"Total hours: {total_mins//60} | Total revenue: ${total_rev:,.0f}\n"
        f"Peak hour: {peak_h}:00 | Peak day: {peak_d}\n"
        f"Preferred facility: {fac.name if fac else top_fac_id}"
    )
    try:
        narrative = await _claude(system, prompt, max_tokens=400)
    except Exception:
        narrative = f"{sport.title()} activity summary for the period."

    return SportReplay(
        sport=sport,
        period=f"Last {days} days",
        total_bookings=len(bookings),
        total_hours=round(total_mins / 60, 1),
        total_revenue=round(total_rev, 2),
        unique_teams=unique_members,
        avg_booking_len=round(total_mins / len(bookings), 0),
        peak_day=peak_d,
        peak_hour=peak_h,
        court_preference=fac.name if fac else None,
        yoy_trend=None,
        ai_narrative=narrative.strip(),
        generated_at=datetime.utcnow(),
    )


@router.get("/facility/{facility_id}", response_model=FacilityTimeline)
async def facility_replay(
    facility_id: str,
    days:        int = Query(30, ge=7, le=365),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Full facility timeline replay for a rolling period."""
    facility = await db.get(Facility, facility_id)
    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")

    cutoff = date.today() - timedelta(days=days)
    r = await db.execute(
        select(Booking).where(and_(
            Booking.facility_id == facility_id,
            Booking.booking_date >= cutoff,
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
        ))
    )
    bookings = r.scalars().all()

    total_rev = sum(float(b.final_price) for b in bookings)
    SLOTS     = days * (CLOSE_HOUR - OPEN_HOUR)
    util      = len(bookings) / max(SLOTS, 1)

    from collections import Counter
    day_c   = Counter(str(b.booking_date) for b in bookings)
    sport_c = Counter(b.sport_type for b in bookings)

    busiest  = max(day_c, key=day_c.get) if day_c else None
    quietest = min(day_c, key=day_c.get) if day_c else None
    top_sport= sport_c.most_common(1)[0][0] if sport_c else None

    # Daily beats
    beats = [
        {"date": d, "bookings": c, "is_peak": c == day_c.get(busiest)}
        for d, c in sorted(day_c.items())[:14]
    ]

    system = (
        f"You are a facility analytics AI for {NXS_CONTEXT} "
        "Write a 2-paragraph facility timeline summary. "
        "Cover utilization patterns, peak days, top sports, revenue, "
        "and one optimization recommendation. No JSON."
    )
    prompt = (
        f"Facility: {facility.name} ({facility.type.value})\n"
        f"Period: last {days} days\n"
        f"Total bookings: {len(bookings)} | Utilization: {util*100:.0f}%\n"
        f"Total revenue: ${total_rev:,.0f}\n"
        f"Top sport: {top_sport} | Busiest day: {busiest} ({day_c.get(busiest, 0)} bookings)\n"
        f"Quietest day: {quietest} ({day_c.get(quietest, 0)} bookings)"
    )
    try:
        narrative = await _claude(system, prompt, max_tokens=350)
    except Exception:
        narrative = f"{facility.name} facility timeline for the period."

    return FacilityTimeline(
        facility_id=facility_id,
        facility_name=facility.name,
        period=f"Last {days} days",
        total_bookings=len(bookings),
        utilization=round(min(util, 1.0), 3),
        revenue=round(total_rev, 2),
        top_sport=top_sport,
        busiest_day=busiest,
        quietest_day=quietest,
        beats=beats,
        ai_narrative=narrative.strip(),
        generated_at=datetime.utcnow(),
    )


@router.get("/feed", response_model=list[FeedItem])
async def activity_feed(
    limit: int = Query(50, ge=10, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Live activity replay feed — the last 48 hours of platform activity
    across all domains, sorted newest first. Used as the dashboard live feed.
    """
    cutoff = datetime.utcnow() - timedelta(hours=48)
    items: list[FeedItem] = []

    # Recent bookings
    bk_r = await db.execute(
        select(Booking)
        .where(Booking.created_at >= cutoff)
        .order_by(desc(Booking.created_at))
        .limit(30)
    )
    for b in bk_r.scalars().all():
        icon = {"confirmed": "✅", "waitlist": "⏳", "cancelled": "❌"}.get(b.status.value, "📅")
        items.append(FeedItem(
            id=b.id, timestamp=b.created_at, domain="booking", event_type=b.status.value,
            title=f"{b.sport_type.title()} booking {b.status.value}",
            detail=f"{b.booking_date} · {b.start_time.strftime('%H:%M')} · ${float(b.final_price):,.0f}",
            value=float(b.final_price), icon=icon,
        ))

    # Recent revenue records
    rv_r = await db.execute(
        select(RevenueRecord)
        .where(RevenueRecord.created_at >= cutoff)
        .order_by(desc(RevenueRecord.created_at))
        .limit(20)
    )
    for r in rv_r.scalars().all():
        items.append(FeedItem(
            id=r.id, timestamp=r.created_at, domain="revenue", event_type="revenue_record",
            title=f"{r.category.value.replace('_',' ').title()} revenue posted",
            detail=f"${float(r.amount):,.0f} · {r.source or r.entity}",
            value=float(r.amount), icon="💰",
        ))

    # Recent members
    mb_r = await db.execute(
        select(Member)
        .where(Member.created_at >= cutoff)
        .order_by(desc(Member.created_at))
        .limit(15)
    )
    for m in mb_r.scalars().all():
        items.append(FeedItem(
            id=m.id, timestamp=m.created_at, domain="member", event_type="enrollment",
            title=f"New {m.tier.value.replace('_',' ').title()} member enrolled",
            detail=f"{m.first_name} {m.last_name} · ${MEMBERSHIP_RATES[m.tier]}/mo",
            value=float(MEMBERSHIP_RATES[m.tier]), icon="👤",
        ))

    # Completed tournament games
    gm_r = await db.execute(
        select(TournamentGame)
        .where(and_(TournamentGame.status == GameStatus.COMPLETED,
                    TournamentGame.scheduled_start >= cutoff))
        .order_by(desc(TournamentGame.scheduled_start))
        .limit(20)
    )
    for g in gm_r.scalars().all():
        score = f"{g.score_a}–{g.score_b}" if g.score_a is not None else "completed"
        items.append(FeedItem(
            id=g.id, timestamp=g.scheduled_start, domain="tournament", event_type="game_result",
            title=f"Game completed · {g.round_name}",
            detail=f"Court {g.court_number} · Final: {score}",
            value=None, icon="🏆",
        ))

    # Sort by timestamp desc and truncate
    items.sort(key=lambda x: x.timestamp, reverse=True)
    return items[:limit]
