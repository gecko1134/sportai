"""
AI Engine router — all Claude-powered intelligence endpoints.

Wraps existing Python modules:
  - demand_forecasting.py
  - churn_prediction.py
  - seasonal_demand_forecaster.py
  - sponsor_renewal_predictor.py
  - grant_success_forecaster.py
  - ai_revenue_maximizer.py
  - ai_event_forecast.py
  - smart_session_suggester.py
  - injury_risk_predictor.py
  - donor_retention_ai.py

Each endpoint calls the Anthropic API (Claude) for AI inference,
feeding structured facility/member/sponsor data as context.
"""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from pydantic import BaseModel
from datetime import date, datetime, timedelta
from typing import Optional
import anthropic
import json

from core.database import get_db
from core.auth import require_role
from core.config import settings
from models.user import User, UserRole
from models.domain import (
    Member, Booking, BookingStatus, Sponsor, RevenueRecord,
    RevenueCategory, Grant, GrantStatus
)

router = APIRouter()
claude = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)


# ── Shared AI call helper ─────────────────────────────────────────────────────

async def _claude(system: str, prompt: str, max_tokens: int = 1000) -> str:
    """Call Claude with structured prompt. Returns text response."""
    msg = claude.messages.create(
        model=settings.CLAUDE_MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text


# ── Schemas ───────────────────────────────────────────────────────────────────

class ChurnRiskResponse(BaseModel):
    member_id: str
    churn_score: float
    risk_level: str  # low | medium | high | critical
    key_factors: list[str]
    recommended_action: str
    retention_offer: str


class DemandForecastResponse(BaseModel):
    facility_id: str
    forecast_date: date
    predicted_bookings: int
    demand_score: float
    peak_hours: list[int]
    recommended_pricing_adjustment: float
    reasoning: str


class SponsorRenewalResponse(BaseModel):
    sponsor_id: str
    renewal_probability: float
    risk_factors: list[str]
    recommended_action: str
    suggested_upsell: Optional[str]


class GrantMatchResponse(BaseModel):
    grant_id: str
    grant_name: str
    funder: str
    match_score: float
    match_reasons: list[str]
    estimated_award: Optional[float]
    deadline: Optional[date]
    requires_foundation: bool


class RevenueInsightResponse(BaseModel):
    period: str
    total_revenue: float
    top_stream: str
    underperforming_streams: list[str]
    ai_recommendations: list[str]
    projected_next_month: float


class DemandRequest(BaseModel):
    facility_id: str
    target_date: date


class GrantMatchRequest(BaseModel):
    focus_area: Optional[str] = "sports, recreation, community, workforce"
    entity: str = "NXS Foundation Inc."  # Must be Foundation for most grants


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/churn/{member_id}", response_model=ChurnRiskResponse)
async def predict_churn(
    member_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Predict churn risk for a member.
    Feeds visit history, tier, tenure into Claude for scoring.
    """
    member = await db.get(Member, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    # Pull visit data
    booking_result = await db.execute(
        select(func.count(Booking.id), func.max(Booking.booking_date)).where(
            and_(Booking.member_id == member_id, Booking.status == BookingStatus.COMPLETED)
        )
    )
    total_visits, last_visit = booking_result.one()
    days_since = (date.today() - last_visit).days if last_visit else 999

    context = {
        "member_tier": member.tier.value,
        "tenure_days": (date.today() - member.join_date).days,
        "total_visits": total_visits or 0,
        "days_since_last_visit": days_since,
        "lifetime_value": float(member.lifetime_value or 0),
    }

    system = (
        "You are a sports facility member retention AI. "
        "Analyze member data and return ONLY valid JSON with keys: "
        "churn_score (0.0-1.0), risk_level (low/medium/high/critical), "
        "key_factors (list of 2-3 strings), recommended_action (string), "
        "retention_offer (string). No preamble, no markdown."
    )
    prompt = f"Member data: {json.dumps(context)}"

    try:
        raw = await _claude(system, prompt)
        data = json.loads(raw.strip().strip("```json").strip("```"))
        # Save score back to member record
        member.churn_score = data["churn_score"]
        return ChurnRiskResponse(member_id=member_id, **data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI inference error: {e}")


@router.post("/demand-forecast", response_model=DemandForecastResponse)
async def forecast_demand(
    req: DemandRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Forecast booking demand for a facility on a target date.
    Uses rolling 30-day historical booking data as context.
    """
    # Pull 30-day history
    cutoff = req.target_date - timedelta(days=30)
    result = await db.execute(
        select(
            Booking.start_time,
            func.count(Booking.id).label("count")
        ).where(
            and_(
                Booking.facility_id == req.facility_id,
                Booking.booking_date >= cutoff,
                Booking.booking_date < req.target_date,
                Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED])
            )
        ).group_by(Booking.start_time)
    )
    hourly_counts = {str(row.start_time): row.count for row in result}

    system = (
        "You are a sports facility demand forecasting AI for NXS National Complex, Proctor MN. "
        "Return ONLY valid JSON with keys: predicted_bookings (int), demand_score (0.0-1.0), "
        "peak_hours (list of ints 0-23), recommended_pricing_adjustment (float, e.g. 1.15 = +15%), "
        "reasoning (string). No preamble."
    )
    prompt = (
        f"Facility: {req.facility_id}\n"
        f"Target date: {req.target_date} ({req.target_date.strftime('%A')})\n"
        f"Historical hourly bookings (last 30 days): {json.dumps(hourly_counts)}"
    )

    try:
        raw = await _claude(system, prompt)
        data = json.loads(raw.strip().strip("```json").strip("```"))
        return DemandForecastResponse(
            facility_id=req.facility_id,
            forecast_date=req.target_date,
            **data,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI inference error: {e}")


@router.get("/sponsor-renewal/{sponsor_id}", response_model=SponsorRenewalResponse)
async def predict_sponsor_renewal(
    sponsor_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Predict likelihood of sponsor contract renewal using engagement data."""
    sponsor = await db.get(Sponsor, sponsor_id)
    if not sponsor:
        raise HTTPException(status_code=404, detail="Sponsor not found")

    days_to_expiry = (sponsor.contract_end - date.today()).days
    context = {
        "tier": sponsor.tier.value,
        "annual_spend": float(sponsor.annual_spend),
        "engagement_score": sponsor.engagement_score,
        "days_to_contract_expiry": days_to_expiry,
        "sector": sponsor.sector,
        "naming_rights": sponsor.naming_rights,
    }

    system = (
        "You are a sports sponsorship retention AI. "
        "Return ONLY valid JSON with keys: renewal_probability (0.0-1.0), "
        "risk_factors (list of strings), recommended_action (string), "
        "suggested_upsell (string or null). No preamble."
    )
    prompt = f"Sponsor data: {json.dumps(context)}"

    try:
        raw = await _claude(system, prompt)
        data = json.loads(raw.strip().strip("```json").strip("```"))
        sponsor.renewal_risk = 1.0 - data["renewal_probability"]
        return SponsorRenewalResponse(sponsor_id=sponsor_id, **data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI inference error: {e}")


@router.post("/grant-match", response_model=list[GrantMatchResponse])
async def match_grants(
    req: GrantMatchRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """
    AI grant matcher — identifies best-fit grants for NXS Foundation.
    Mirrors grant_match_ai.py and program_grant_opportunity_matcher.py.
    CRITICAL: Foundation grants (CDBG, USDA, MN DEED, AmeriCorps, MN DNR)
    are only available to NXS Foundation Inc. (501c3), not NXS Development LLC.
    """
    existing_result = await db.execute(select(Grant))
    existing = {g.name for g in existing_result.scalars().all()}

    system = (
        "You are a grant matching AI for NXS Foundation Inc. (501c3), the nonprofit arm of NXS National Complex "
        "in Proctor, MN. The complex includes a 171,700 sqft sports dome, 36,100 sqft hardcourt dome, "
        "health center, nature trails connecting to Superior Hiking Trail and Willard Munger State Trail, "
        "campground, and outdoor soccer fields. "
        "Return ONLY a valid JSON array of grant objects with keys: "
        "grant_name, funder, match_score (0.0-1.0), match_reasons (list), "
        "estimated_award (number or null), deadline (YYYY-MM-DD or null), "
        "requires_foundation (bool). No preamble. Include 5-8 grants."
    )
    prompt = (
        f"Focus area: {req.focus_area}\n"
        f"Applying entity: {req.entity}\n"
        f"Current date: {date.today()}\n"
        f"Already tracked grants: {list(existing)[:10]}"
    )

    try:
        raw = await _claude(system, prompt, max_tokens=2000)
        grants_data = json.loads(raw.strip().strip("```json").strip("```"))
        results = []
        for i, g in enumerate(grants_data):
            results.append(GrantMatchResponse(
                grant_id=f"ai-match-{i}",
                grant_name=g["grant_name"],
                funder=g["funder"],
                match_score=g["match_score"],
                match_reasons=g["match_reasons"],
                estimated_award=g.get("estimated_award"),
                deadline=g.get("deadline"),
                requires_foundation=g.get("requires_foundation", True),
            ))
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI inference error: {e}")


@router.get("/revenue-insights", response_model=RevenueInsightResponse)
async def revenue_insights(
    period: str = "last_30_days",
    current_user: User = Depends(require_role(UserRole.INVESTOR)),
    db: AsyncSession = Depends(get_db),
):
    """
    AI revenue analysis. Investor+ access.
    Mirrors ai_revenue_maximizer.py and financial_trend_dashboard_generator.py.
    """
    cutoff = date.today() - timedelta(days=30)
    result = await db.execute(
        select(
            RevenueRecord.category,
            func.sum(RevenueRecord.amount).label("total")
        ).where(RevenueRecord.date >= cutoff)
         .group_by(RevenueRecord.category)
    )
    by_category = {row.category.value: float(row.total) for row in result}
    total = sum(by_category.values())

    system = (
        "You are a financial intelligence AI for NXS National Complex. "
        "Return ONLY valid JSON with keys: top_stream (string), "
        "underperforming_streams (list of strings), "
        "ai_recommendations (list of 3-4 actionable strings), "
        "projected_next_month (number). No preamble."
    )
    prompt = (
        f"Period: {period}\n"
        f"Total revenue: ${total:,.0f}\n"
        f"Revenue by category: {json.dumps(by_category)}\n"
        f"Target Year 1: $16,968,000 | Year 5: $35,640,000"
    )

    try:
        raw = await _claude(system, prompt)
        data = json.loads(raw.strip().strip("```json").strip("```"))
        return RevenueInsightResponse(
            period=period,
            total_revenue=total,
            **data,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI inference error: {e}")


@router.get("/facility-chat")
async def facility_chat(
    message: str,
    current_user: User = Depends(require_role(UserRole.MEMBER)),
):
    """
    Conversational AI assistant for members and staff.
    Mirrors ai_facility_chat.py. Knows NXS campus specs.
    """
    system = (
        "You are the NXS National Complex AI assistant at 704 Kirkus Street, Proctor, MN. "
        "The campus includes: Large Dome (294'x584', 171,700 sqft full turf), "
        "Smaller Dome (36,100 sqft hardcourt), Health Center (15,700 sqft), "
        "Hotel (85 units), Apartments (40 units), 2 outdoor soccer fields (195'x330'), "
        "tent/RV campground, and trails connecting to the Superior Hiking Trail, "
        "Willard Munger State Trail, and Carlton County snowmobile corridor. "
        "Total parking: 1,656 stalls. "
        "Be helpful, concise, and friendly. Direct complex questions to staff."
    )
    try:
        response = await _claude(system, message, max_tokens=500)
        return {"response": response}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
