"""
Membership AI — NXS National Complex

Claude-powered membership intelligence layer. Goes beyond the basic churn
endpoint in ai_engine.py to provide a full retention operating system:

  Health Scoring   — composite engagement metric per member (visit cadence,
                     spend velocity, tenure, tier fit)
  Batch Churn      — score all active members in one pass, persist to DB
  Risk Queue       — ranked action list with AI retention offer per member
  LTV Forecast     — predicted 12-month lifetime value
  Upgrade Radar    — members ready to move up a tier
  Win-Back Engine  — lapsed members (60+ days) with personalized re-engagement
  Cohort Analysis  — retention curves by join quarter and tier
  Segment Narrative— Claude-written strategic summary of the member base
  Campaign Builder — Claude generates full retention campaign copy for a segment

Endpoints:
  GET  /api/membership-ai/summary           → portfolio KPIs + AI narrative
  POST /api/membership-ai/batch-score       → score all active members (staff+)
  GET  /api/membership-ai/risk-queue        → ranked at-risk action list
  GET  /api/membership-ai/health/{id}       → single member health card
  POST /api/membership-ai/retention-offer/{id} → personalized Claude offer
  GET  /api/membership-ai/upgrade-radar     → tier upgrade candidates
  GET  /api/membership-ai/win-back          → lapsed member win-back list
  GET  /api/membership-ai/ltv-forecast      → predicted LTV per member
  GET  /api/membership-ai/cohort            → cohort retention by join quarter
  POST /api/membership-ai/campaign          → campaign copy for a segment
"""

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from pydantic import BaseModel, Field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional
import anthropic
import json
import asyncio
import math

from core.database import get_db
from core.auth import require_role
from core.config import settings
from models.user import User, UserRole
from models.domain import (
    Member, MembershipTier, MEMBERSHIP_RATES,
    Booking, BookingStatus,
)

router = APIRouter()
claude_client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

# ── Constants ─────────────────────────────────────────────────────────────────

TIER_ORDER = [
    MembershipTier.YOUTH_SENIOR,
    MembershipTier.COMMUNITY,
    MembershipTier.PREMIER,
    MembershipTier.CHAMPIONSHIP,
    MembershipTier.ELITE_PERFORMANCE,
]
TIER_NEXT = {TIER_ORDER[i]: TIER_ORDER[i+1] for i in range(len(TIER_ORDER)-1)}
LAPSED_DAYS   = 60    # no visit = lapsed
WINBACK_DAYS  = 180   # too far gone for standard win-back
AT_RISK_SCORE = 0.55  # churn threshold for risk queue

# ── Claude helper ─────────────────────────────────────────────────────────────

async def _claude(system: str, prompt: str, max_tokens: int = 1000) -> str:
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

# ── Health score engine ───────────────────────────────────────────────────────

def _health_score(
    tenure_days: int,
    total_visits: int,
    days_since_visit: int,
    lifetime_value: float,
    tier: MembershipTier,
    monthly_rate: int,
) -> dict:
    """
    Composite 0–100 health score. Four dimensions:
      Recency   (30%) — days since last visit
      Frequency (30%) — visits per month of tenure
      Value     (25%) — LTV vs. expected (tenure × monthly rate)
      Tenure    (15%) — raw longevity bonus
    """
    # Recency score (0-100)
    if days_since_visit <= 7:
        recency = 100
    elif days_since_visit <= 14:
        recency = 85
    elif days_since_visit <= 30:
        recency = 65
    elif days_since_visit <= 45:
        recency = 40
    elif days_since_visit <= 60:
        recency = 20
    else:
        recency = max(0, 20 - (days_since_visit - 60) // 10)

    # Frequency score (0-100)
    months = max(1, tenure_days / 30)
    visits_per_month = total_visits / months
    frequency = min(100, visits_per_month * 25)  # 4+/mo = 100

    # Value score (0-100)
    expected_ltv = (tenure_days / 30) * monthly_rate
    if expected_ltv > 0:
        ltv_ratio = lifetime_value / expected_ltv
        value = min(100, ltv_ratio * 80)
    else:
        value = 50

    # Tenure bonus (0-100)
    tenure_score = min(100, tenure_days / 365 * 50)  # 2yr = 100

    # Weighted composite
    score = (
        recency  * 0.30 +
        frequency * 0.30 +
        value    * 0.25 +
        tenure_score * 0.15
    )

    if score >= 80:   level, color = "Champion",   "green"
    elif score >= 60: level, color = "Engaged",    "blue"
    elif score >= 40: level, color = "At Risk",    "yellow"
    elif score >= 20: level, color = "Lapsing",    "orange"
    else:             level, color = "Critical",   "red"

    return {
        "score":         round(score, 1),
        "level":         level,
        "color":         color,
        "dimensions": {
            "recency":   round(recency, 1),
            "frequency": round(frequency, 1),
            "value":     round(value, 1),
            "tenure":    round(tenure_score, 1),
        },
    }

async def _member_stats(db: AsyncSession, member_id: str) -> dict:
    """Pull visit/spend stats for a member."""
    result = await db.execute(
        select(
            func.count(Booking.id).label("total_visits"),
            func.max(Booking.booking_date).label("last_visit"),
            func.sum(Booking.final_price).label("total_spend"),
        ).where(
            and_(
                Booking.member_id == member_id,
                Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
            )
        )
    )
    row = result.one()
    total_visits = row.total_visits or 0
    last_visit   = row.last_visit
    total_spend  = float(row.total_spend or 0)
    days_since   = (date.today() - last_visit).days if last_visit else 999

    # Visits last 30 days
    cutoff_30 = date.today() - timedelta(days=30)
    r30 = await db.execute(
        select(func.count(Booking.id)).where(
            and_(
                Booking.member_id == member_id,
                Booking.booking_date >= cutoff_30,
                Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
            )
        )
    )
    visits_30d = r30.scalar() or 0

    # Favourite sport
    sport_result = await db.execute(
        select(Booking.sport_type, func.count(Booking.id).label("cnt"))
        .where(Booking.member_id == member_id)
        .group_by(Booking.sport_type)
        .order_by(func.count(Booking.id).desc())
        .limit(1)
    )
    sport_row    = sport_result.one_or_none()
    fav_sport    = sport_row[0] if sport_row else None

    return {
        "total_visits":   total_visits,
        "last_visit":     last_visit,
        "days_since":     days_since,
        "total_spend":    total_spend,
        "visits_30d":     visits_30d,
        "fav_sport":      fav_sport,
    }

# ── Schemas ───────────────────────────────────────────────────────────────────

class MemberHealthCard(BaseModel):
    member_id:        str
    name:             str
    tier:             str
    monthly_rate:     int
    join_date:        date
    tenure_days:      int
    days_since_visit: int
    total_visits:     int
    visits_30d:       int
    fav_sport:        Optional[str]
    lifetime_value:   float
    churn_score:      Optional[float]
    health:           dict     # score, level, color, dimensions
    predicted_ltv_12m: Optional[float]

class RetentionOffer(BaseModel):
    member_id:   str
    name:        str
    tier:        str
    risk_level:  str
    offer_type:  str     # discount / upgrade / experience / re-engagement
    headline:    str
    body:        str
    cta:         str
    urgency:     str
    est_value:   float   # monthly revenue at risk
    generated_at: datetime

class RiskQueueItem(BaseModel):
    member_id:        str
    name:             str
    email:            str
    tier:             str
    churn_score:      float
    risk_level:       str
    days_since_visit: int
    health_score:     float
    est_monthly_value: float
    key_signal:       str     # single sentence
    recommended_action: str

class UpgradeCandidate(BaseModel):
    member_id:         str
    name:              str
    current_tier:      str
    target_tier:       str
    current_rate:      int
    target_rate:       int
    upgrade_delta:     int
    visits_per_month:  float
    tenure_months:     int
    confidence:        str    # low / medium / high
    reason:            str

class WinBackMember(BaseModel):
    member_id:          str
    name:               str
    email:              str
    tier:               str
    days_inactive:      int
    last_visit:         Optional[date]
    total_visits:       int
    lifetime_value:     float
    est_monthly_value:  float
    win_back_strategy:  str
    offer_hook:         str

class LTVForecast(BaseModel):
    member_id:         str
    name:              str
    tier:              str
    current_ltv:       float
    predicted_ltv_12m: float
    predicted_ltv_24m: float
    monthly_rate:      int
    churn_probability: float
    expected_tenure_months: float
    confidence:        str

class CohortRow(BaseModel):
    cohort:            str      # "2025-Q1"
    tier:              str
    enrolled:          int
    active_90d:        int
    retention_pct:     float
    avg_ltv:           float
    avg_churn_score:   Optional[float]

class PortfolioSummary(BaseModel):
    generated_at:      datetime
    total_active:      int
    mrr:               float
    arr:               float
    avg_health_score:  float
    critical_count:    int     # health < 20
    at_risk_count:     int     # health 20–40
    champion_count:    int     # health >= 80
    lapsed_count:      int     # 60+ days no visit
    winback_pipeline:  float   # MRR at risk from lapsed
    top_tier:          str
    ai_narrative:      str

class CampaignRequest(BaseModel):
    segment:           str     # champion / at_risk / lapsed / new / upgrade
    tone:              str = "warm"   # warm / urgent / exclusive / friendly
    include_offer:     bool = True
    custom_context:    Optional[str] = None

class CampaignCopy(BaseModel):
    segment:    str
    subject:    str
    preview:    str
    body_html:  str
    sms_text:   str
    push_title: str
    push_body:  str
    generated_at: datetime

class BatchScoreResult(BaseModel):
    scored:     int
    updated:    int
    critical:   int
    high_risk:  int
    duration_ms: int

# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/summary", response_model=PortfolioSummary)
async def membership_summary(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Portfolio KPIs + Claude narrative. Primary Membership AI dashboard entry point."""
    result = await db.execute(select(Member).where(Member.is_active == True))
    members = result.scalars().all()
    if not members:
        raise HTTPException(status_code=404, detail="No active members found")

    today    = date.today()
    cutoff90 = today - timedelta(days=90)

    # Pull last-visit per member
    visit_result = await db.execute(
        select(Booking.member_id, func.max(Booking.booking_date))
        .where(Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]))
        .group_by(Booking.member_id)
    )
    last_visits = {row[0]: row[1] for row in visit_result.all()}

    # Pull visit counts (30d) per member
    visit_30_result = await db.execute(
        select(Booking.member_id, func.count(Booking.id))
        .where(and_(
            Booking.booking_date >= today - timedelta(days=30),
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
        ))
        .group_by(Booking.member_id)
    )
    visits_30d = {row[0]: row[1] for row in visit_30_result.all()}

    # Compute health scores
    health_scores = []
    critical = at_risk = champions = lapsed = 0
    lapsed_mrr = 0.0

    for m in members:
        lv = last_visits.get(m.id)
        days_since = (today - lv).days if lv else 999
        tenure     = (today - m.join_date).days
        rate       = MEMBERSHIP_RATES[m.tier]
        stats = {
            "total_visits": visits_30d.get(m.id, 0),
            "days_since":   days_since,
        }
        h = _health_score(tenure, visits_30d.get(m.id, 0), days_since, float(m.lifetime_value or 0), m.tier, rate)
        health_scores.append(h["score"])

        if h["score"] < 20:   critical += 1
        elif h["score"] < 40: at_risk  += 1
        elif h["score"] >= 80: champions += 1

        if days_since >= LAPSED_DAYS:
            lapsed += 1
            lapsed_mrr += rate

    mrr = float(sum(MEMBERSHIP_RATES[m.tier] for m in members))
    avg_health = sum(health_scores) / len(health_scores)

    from collections import Counter
    tier_counts = Counter(m.tier for m in members)
    top_tier = tier_counts.most_common(1)[0][0].value if tier_counts else "community"

    # Claude narrative
    stats_ctx = {
        "active_members": len(members),
        "mrr": round(mrr, 0),
        "avg_health_score": round(avg_health, 1),
        "champions": champions,
        "at_risk": at_risk,
        "critical": critical,
        "lapsed": lapsed,
        "lapsed_mrr_at_risk": round(lapsed_mrr, 0),
        "top_tier": top_tier,
    }
    system = (
        "You are a membership intelligence AI for NXS National Complex in Proctor, MN. "
        "Write a 2-3 sentence strategic narrative for the operations team summarizing "
        "membership health, key risks, and one clear priority action. "
        "Be direct, specific, data-driven. No preamble."
    )
    try:
        narrative = await _claude(system, json.dumps(stats_ctx), max_tokens=200)
    except Exception:
        narrative = "Membership analytics loaded. Review at-risk queue for priority retention actions."

    return PortfolioSummary(
        generated_at=datetime.utcnow(),
        total_active=len(members),
        mrr=round(mrr, 2),
        arr=round(mrr * 12, 2),
        avg_health_score=round(avg_health, 1),
        critical_count=critical,
        at_risk_count=at_risk,
        champion_count=champions,
        lapsed_count=lapsed,
        winback_pipeline=round(lapsed_mrr, 2),
        top_tier=top_tier,
        ai_narrative=narrative.strip(),
    )


@router.post("/batch-score", response_model=BatchScoreResult)
async def batch_score_members(
    limit: int = Query(100, ge=10, le=500, description="Max members to score per call"),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Batch-score all active members through Claude churn model.
    Persists churn_score back to members table.
    Scores in parallel batches of 5 to respect rate limits.
    """
    import time
    t0 = time.monotonic()

    result = await db.execute(
        select(Member).where(Member.is_active == True).limit(limit)
    )
    members = result.scalars().all()
    if not members:
        raise HTTPException(status_code=404, detail="No active members")

    # Load booking stats for all members in bulk
    mid_list = [m.id for m in members]
    visits_result = await db.execute(
        select(
            Booking.member_id,
            func.count(Booking.id).label("total"),
            func.max(Booking.booking_date).label("last_visit"),
        )
        .where(and_(
            Booking.member_id.in_(mid_list),
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
        ))
        .group_by(Booking.member_id)
    )
    stats_map = {row[0]: {"total": row[1], "last": row[2]} for row in visits_result.all()}

    system = (
        "You are a sports facility churn prediction AI. "
        "Analyze member data and return ONLY valid JSON with keys: "
        "churn_score (0.0-1.0), risk_level (low/medium/high/critical), "
        "key_signal (single short phrase explaining the top risk factor). "
        "No preamble. No markdown."
    )

    scored = updated = critical = high_risk = 0

    # Process in batches of 5 (parallel Claude calls)
    BATCH = 5
    for i in range(0, len(members), BATCH):
        batch = members[i:i+BATCH]
        tasks = []
        contexts = []

        for m in batch:
            s = stats_map.get(m.id, {"total": 0, "last": None})
            lv = s["last"]
            days_since = (date.today() - lv).days if lv else 999
            tenure = (date.today() - m.join_date).days

            ctx = {
                "tier":            m.tier.value,
                "monthly_rate":    MEMBERSHIP_RATES[m.tier],
                "tenure_days":     tenure,
                "total_visits":    s["total"],
                "days_since_last": days_since,
                "lifetime_value":  float(m.lifetime_value or 0),
            }
            contexts.append((m, ctx))
            tasks.append(_claude(system, json.dumps(ctx), max_tokens=150))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for (m, ctx), raw in zip(contexts, results):
            scored += 1
            if isinstance(raw, Exception):
                continue
            try:
                data = _parse_json(raw)
                m.churn_score = float(data["churn_score"])
                updated += 1
                rl = data.get("risk_level", "")
                if rl == "critical": critical += 1
                elif rl == "high":   high_risk += 1
            except Exception:
                pass

    await db.flush()
    duration_ms = int((time.monotonic() - t0) * 1000)

    return BatchScoreResult(
        scored=scored,
        updated=updated,
        critical=critical,
        high_risk=high_risk,
        duration_ms=duration_ms,
    )


@router.get("/risk-queue", response_model=list[RiskQueueItem])
async def risk_queue(
    threshold: float = Query(AT_RISK_SCORE, ge=0.0, le=1.0),
    limit:     int   = Query(50, ge=5, le=200),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Ranked at-risk action queue. Members with churn_score >= threshold,
    sorted by (revenue × risk) — highest financial exposure first.
    """
    result = await db.execute(
        select(Member).where(
            and_(Member.is_active == True, Member.churn_score >= threshold)
        )
    )
    members = result.scalars().all()

    today = date.today()
    visits_result = await db.execute(
        select(Booking.member_id, func.max(Booking.booking_date))
        .where(Booking.member_id.in_([m.id for m in members]))
        .group_by(Booking.member_id)
    )
    last_visits = {row[0]: row[1] for row in visits_result.all()}

    risk_map = {
        "critical": "Immediate personal outreach + full retention offer",
        "high":     "Targeted win-back campaign + tier incentive",
        "medium":   "Engagement nudge + booking reminder series",
        "low":      "Automated re-engagement email",
    }

    items = []
    for m in members:
        lv = last_visits.get(m.id)
        days_since = (today - lv).days if lv else 999
        tenure     = (today - m.join_date).days
        rate       = MEMBERSHIP_RATES[m.tier]
        h          = _health_score(tenure, 0, days_since, float(m.lifetime_value or 0), m.tier, rate)
        churn      = float(m.churn_score)

        if churn >= 0.80: risk_level = "critical"
        elif churn >= 0.65: risk_level = "high"
        elif churn >= 0.45: risk_level = "medium"
        else:              risk_level = "low"

        key_signal = (
            "No visit in 90+ days" if days_since > 90
            else f"No visit in {days_since} days"
            if days_since > 30
            else "Below expected engagement frequency"
        )

        items.append(RiskQueueItem(
            member_id=m.id,
            name=f"{m.first_name} {m.last_name}",
            email=m.email,
            tier=m.tier.value,
            churn_score=round(churn, 3),
            risk_level=risk_level,
            days_since_visit=days_since,
            health_score=h["score"],
            est_monthly_value=float(rate),
            key_signal=key_signal,
            recommended_action=risk_map.get(risk_level, "Monitor"),
        ))

    # Sort by revenue × risk (highest loss exposure first)
    items.sort(key=lambda x: x.est_monthly_value * x.churn_score, reverse=True)
    return items[:limit]


@router.get("/health/{member_id}", response_model=MemberHealthCard)
async def member_health(
    member_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Full health card for a single member — all dimensions, LTV forecast."""
    m = await db.get(Member, member_id)
    if not m:
        raise HTTPException(status_code=404, detail="Member not found")

    stats    = await _member_stats(db, member_id)
    tenure   = (date.today() - m.join_date).days
    rate     = MEMBERSHIP_RATES[m.tier]
    health   = _health_score(tenure, stats["total_visits"], stats["days_since"],
                             float(m.lifetime_value or 0), m.tier, rate)

    churn    = float(m.churn_score) if m.churn_score else None
    survive  = 1.0 - (churn or 0.2)
    expected_months = min(60, survive / max(0.01, (churn or 0.2)) * 12)
    ltv_12m  = rate * min(12, expected_months) * survive

    return MemberHealthCard(
        member_id=m.id,
        name=f"{m.first_name} {m.last_name}",
        tier=m.tier.value,
        monthly_rate=rate,
        join_date=m.join_date,
        tenure_days=tenure,
        days_since_visit=stats["days_since"],
        total_visits=stats["total_visits"],
        visits_30d=stats["visits_30d"],
        fav_sport=stats["fav_sport"],
        lifetime_value=float(m.lifetime_value or 0),
        churn_score=churn,
        health=health,
        predicted_ltv_12m=round(ltv_12m, 2),
    )


@router.post("/retention-offer/{member_id}", response_model=RetentionOffer)
async def generate_retention_offer(
    member_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Claude generates a personalized retention offer for one member.
    Considers tier, tenure, sport preference, churn signal, and MRR at stake.
    """
    m = await db.get(Member, member_id)
    if not m:
        raise HTTPException(status_code=404, detail="Member not found")

    stats  = await _member_stats(db, member_id)
    tenure = (date.today() - m.join_date).days
    rate   = MEMBERSHIP_RATES[m.tier]
    churn  = float(m.churn_score) if m.churn_score else 0.5

    if churn >= 0.75: risk_level = "critical"
    elif churn >= 0.55: risk_level = "high"
    elif churn >= 0.35: risk_level = "medium"
    else:              risk_level = "low"

    ctx = {
        "name":            m.first_name,
        "tier":            m.tier.value,
        "monthly_rate":    rate,
        "tenure_months":   tenure // 30,
        "days_inactive":   stats["days_since"],
        "total_visits":    stats["total_visits"],
        "fav_sport":       stats["fav_sport"] or "general",
        "churn_score":     round(churn, 2),
        "risk_level":      risk_level,
        "mrr_at_stake":    rate,
    }

    system = (
        "You are the NXS National Complex member retention AI. "
        "NXS is a world-class sports campus in Proctor, MN: 171,700 sqft dome, health center, "
        "campground, trails, and elite training. "
        "Generate a personalized retention offer. "
        "Return ONLY valid JSON with keys: "
        "offer_type (discount/upgrade/experience/re-engagement), "
        "headline (max 10 words, punchy), "
        "body (2-3 sentences, personal and warm), "
        "cta (call-to-action button text, max 6 words), "
        "urgency (time-limited hook, 1 sentence). "
        "No preamble. No markdown."
    )

    try:
        raw  = await _claude(system, json.dumps(ctx), max_tokens=400)
        data = _parse_json(raw)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI generation error: {e}")

    return RetentionOffer(
        member_id=m.id,
        name=f"{m.first_name} {m.last_name}",
        tier=m.tier.value,
        risk_level=risk_level,
        offer_type=data["offer_type"],
        headline=data["headline"],
        body=data["body"],
        cta=data["cta"],
        urgency=data["urgency"],
        est_value=float(rate),
        generated_at=datetime.utcnow(),
    )


@router.get("/upgrade-radar", response_model=list[UpgradeCandidate])
async def upgrade_radar(
    min_visits_per_month: float = Query(3.5),
    min_tenure_months:    int   = Query(3),
    limit:                int   = Query(30, ge=5, le=100),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Identifies members most likely to upgrade based on visit frequency
    and tenure. Excludes Elite Performance (already at max tier).
    """
    result = await db.execute(
        select(Member).where(
            and_(
                Member.is_active == True,
                Member.tier != MembershipTier.ELITE_PERFORMANCE,
                Member.churn_score < 0.4,   # not at-risk members
            )
        )
    )
    members = result.scalars().all()

    # Bulk visit stats
    mid_list = [m.id for m in members]
    visits_result = await db.execute(
        select(Booking.member_id, func.count(Booking.id))
        .where(and_(
            Booking.member_id.in_(mid_list),
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
        ))
        .group_by(Booking.member_id)
    )
    visit_counts = {row[0]: row[1] for row in visits_result.all()}

    today = date.today()
    candidates = []

    for m in members:
        tenure_months = max(1, (today - m.join_date).days / 30)
        if tenure_months < min_tenure_months:
            continue

        total_visits   = visit_counts.get(m.id, 0)
        visits_per_month = total_visits / tenure_months

        if visits_per_month < min_visits_per_month:
            continue

        next_tier = TIER_NEXT.get(m.tier)
        if not next_tier:
            continue

        current_rate = MEMBERSHIP_RATES[m.tier]
        target_rate  = MEMBERSHIP_RATES[next_tier]

        # Confidence: higher visit rate and longer tenure = higher confidence
        if visits_per_month >= 6 and tenure_months >= 6:
            confidence = "high"
        elif visits_per_month >= 4 or tenure_months >= 4:
            confidence = "medium"
        else:
            confidence = "low"

        reason = (
            f"{visits_per_month:.1f} visits/month over {int(tenure_months)} months "
            f"exceeds {m.tier.value} utilization pattern — {next_tier.value} unlocks additional benefits"
        )

        candidates.append(UpgradeCandidate(
            member_id=m.id,
            name=f"{m.first_name} {m.last_name}",
            current_tier=m.tier.value,
            target_tier=next_tier.value,
            current_rate=current_rate,
            target_rate=target_rate,
            upgrade_delta=target_rate - current_rate,
            visits_per_month=round(visits_per_month, 1),
            tenure_months=int(tenure_months),
            confidence=confidence,
            reason=reason,
        ))

    # Sort by upgrade delta × confidence weight
    weight = {"high": 1.0, "medium": 0.7, "low": 0.4}
    candidates.sort(key=lambda c: c.upgrade_delta * weight.get(c.confidence, 0.5), reverse=True)
    return candidates[:limit]


@router.get("/win-back", response_model=list[WinBackMember])
async def win_back_list(
    min_inactive_days: int = Query(LAPSED_DAYS, ge=30, le=365),
    max_inactive_days: int = Query(WINBACK_DAYS, ge=60),
    limit:             int = Query(50, ge=5, le=200),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Members who've gone dark but haven't hit the point of no return.
    Sorted by LTV × recency (most valuable recent lapses first).
    """
    result = await db.execute(select(Member).where(Member.is_active == True))
    members = result.scalars().all()

    today = date.today()
    mid_list = [m.id for m in members]

    visits_result = await db.execute(
        select(
            Booking.member_id,
            func.max(Booking.booking_date).label("last"),
            func.count(Booking.id).label("total"),
        )
        .where(Booking.member_id.in_(mid_list))
        .group_by(Booking.member_id)
    )
    stats_map = {row[0]: {"last": row[1], "total": row[2]} for row in visits_result.all()}

    STRATEGIES = {
        (60, 90):  ("Personal call + 2-month credit",      "Your favourite court is waiting — comeback credit inside"),
        (90, 120): ("Email series + discounted rejoin",     "We miss you at NXS — here's 30% off your next month"),
        (120, 180):("Last-chance win-back offer",          "One last offer before we close your spot to the waitlist"),
    }

    items = []
    for m in members:
        s = stats_map.get(m.id, {"last": None, "total": 0})
        lv = s["last"]
        days = (today - lv).days if lv else 999

        if days < min_inactive_days or days > max_inactive_days:
            continue

        rate = MEMBERSHIP_RATES[m.tier]

        strategy, hook = ("General re-engagement", "Come back to NXS")
        for (lo, hi), (strat, h) in STRATEGIES.items():
            if lo <= days < hi:
                strategy, hook = strat, h
                break

        items.append(WinBackMember(
            member_id=m.id,
            name=f"{m.first_name} {m.last_name}",
            email=m.email,
            tier=m.tier.value,
            days_inactive=days,
            last_visit=lv,
            total_visits=s["total"],
            lifetime_value=float(m.lifetime_value or 0),
            est_monthly_value=float(rate),
            win_back_strategy=strategy,
            offer_hook=hook,
        ))

    # LTV × recency (most valuable, most recent lapses first)
    items.sort(key=lambda x: (x.lifetime_value / max(1, x.days_inactive)), reverse=True)
    return items[:limit]


@router.get("/ltv-forecast", response_model=list[LTVForecast])
async def ltv_forecast(
    tier:  Optional[MembershipTier] = Query(None),
    limit: int                      = Query(100, ge=10, le=500),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Predicted 12-month and 24-month LTV for active members.
    Uses churn probability to compute expected tenure.
    """
    query = select(Member).where(Member.is_active == True)
    if tier:
        query = query.where(Member.tier == tier)
    result = await db.execute(query.limit(limit))
    members = result.scalars().all()

    items = []
    for m in members:
        rate   = MEMBERSHIP_RATES[m.tier]
        churn  = float(m.churn_score) if m.churn_score else 0.2
        survive = max(0.01, 1.0 - churn)

        # Expected months remaining using geometric series
        # E[months] = survive / churn (mean of geometric distribution)
        expected_months = survive / max(0.01, churn)
        ltv_12 = rate * min(12, expected_months) * survive
        ltv_24 = rate * min(24, expected_months * 1.8) * survive

        if churn >= 0.75: conf = "low"
        elif churn >= 0.40: conf = "medium"
        else:              conf = "high"

        items.append(LTVForecast(
            member_id=m.id,
            name=f"{m.first_name} {m.last_name}",
            tier=m.tier.value,
            current_ltv=float(m.lifetime_value or 0),
            predicted_ltv_12m=round(ltv_12, 2),
            predicted_ltv_24m=round(ltv_24, 2),
            monthly_rate=rate,
            churn_probability=round(churn, 3),
            expected_tenure_months=round(expected_months, 1),
            confidence=conf,
        ))

    items.sort(key=lambda x: x.predicted_ltv_12m, reverse=True)
    return items


@router.get("/cohort", response_model=list[CohortRow])
async def cohort_analysis(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Cohort retention table by join quarter × tier.
    active_90d = members with at least one booking in last 90 days.
    """
    result = await db.execute(select(Member).where(Member.is_active == True))
    members = result.scalars().all()

    today    = date.today()
    cutoff90 = today - timedelta(days=90)

    # Active members in last 90 days
    active_result = await db.execute(
        select(Booking.member_id)
        .where(and_(
            Booking.booking_date >= cutoff90,
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]),
        ))
        .distinct()
    )
    active_90d_set = {row[0] for row in active_result.all()}

    def _quarter(d: date) -> str:
        q = (d.month - 1) // 3 + 1
        return f"{d.year}-Q{q}"

    from collections import defaultdict
    cohorts: dict[tuple, list] = defaultdict(list)
    for m in members:
        key = (_quarter(m.join_date), m.tier.value)
        cohorts[key].append(m)

    rows = []
    for (cohort, tier), cohort_members in sorted(cohorts.items()):
        enrolled    = len(cohort_members)
        active      = sum(1 for m in cohort_members if m.id in active_90d_set)
        avg_ltv     = sum(float(m.lifetime_value or 0) for m in cohort_members) / enrolled
        churn_scores = [float(m.churn_score) for m in cohort_members if m.churn_score is not None]
        avg_churn   = sum(churn_scores) / len(churn_scores) if churn_scores else None

        rows.append(CohortRow(
            cohort=cohort,
            tier=tier,
            enrolled=enrolled,
            active_90d=active,
            retention_pct=round(active / enrolled * 100, 1),
            avg_ltv=round(avg_ltv, 2),
            avg_churn_score=round(avg_churn, 3) if avg_churn else None,
        ))

    return rows


@router.post("/campaign", response_model=CampaignCopy)
async def generate_campaign(
    req: CampaignRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Claude writes a full multi-channel retention campaign:
    email subject + preview + body, SMS, push notification.
    Segment options: champion / at_risk / lapsed / new / upgrade
    """
    # Load segment stats for context
    result = await db.execute(select(Member).where(Member.is_active == True))
    members = result.scalars().all()

    SEGMENT_DESC = {
        "champion":  "high-engagement loyal members (health score 80+, visiting 4+x/month)",
        "at_risk":   "members with declining visit frequency and elevated churn score (0.55+)",
        "lapsed":    "members who haven't visited in 60–180 days but haven't cancelled",
        "new":       "members who joined in the last 60 days — onboarding window",
        "upgrade":   "members visiting more than their tier suggests — prime upgrade candidates",
    }

    seg_count = len(members)
    seg_mrr   = sum(MEMBERSHIP_RATES[m.tier] for m in members)

    system = (
        "You are the NXS National Complex marketing AI. "
        "NXS is a premier multi-sport campus in Proctor, MN: 171,700 sqft dome, "
        "hardcourt dome, health center, campground, and trails to Superior Hiking Trail. "
        "Write a complete multi-channel retention campaign. "
        "Return ONLY valid JSON with keys: "
        "subject (email subject, max 60 chars), "
        "preview (email preview text, max 90 chars), "
        "body_html (HTML email body, 3-4 short paragraphs with a clear CTA button), "
        "sms_text (SMS, max 160 chars with opt-out), "
        "push_title (push notification title, max 40 chars), "
        "push_body (push notification body, max 90 chars). "
        "No preamble. No markdown wrapper."
    )

    prompt = (
        f"Segment: {req.segment} — {SEGMENT_DESC.get(req.segment, req.segment)}\n"
        f"Tone: {req.tone}\n"
        f"Include offer: {req.include_offer}\n"
        f"Segment size: ~{seg_count} members | Segment MRR: ${seg_mrr:,.0f}\n"
        f"Facility: NXS National Complex, Proctor MN\n"
        + (f"Additional context: {req.custom_context}\n" if req.custom_context else "")
    )

    try:
        raw  = await _claude(system, prompt, max_tokens=1200)
        data = _parse_json(raw)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Campaign generation error: {e}")

    return CampaignCopy(
        segment=req.segment,
        subject=data["subject"],
        preview=data["preview"],
        body_html=data["body_html"],
        sms_text=data["sms_text"],
        push_title=data["push_title"],
        push_body=data["push_body"],
        generated_at=datetime.utcnow(),
    )
