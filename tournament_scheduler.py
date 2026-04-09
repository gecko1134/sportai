"""
SportAI Suite — Onboarding Router
===================================
Post-signup wizard backend. Guides new tenants through:
  Step 1  — Organization info
  Step 2  — Facility & surface configuration
  Step 3  — Staff invitations & role assignment
  Step 4  — AI module selection
  Step 5  — Billing plan confirmation
  Step 6  — Go-live (seed data + completion)

Endpoints:
  GET  /api/onboarding/status           → Current step + completion state
  POST /api/onboarding/organization     → Save org info (step 1)
  POST /api/onboarding/facilities       → Save surface config (step 2)
  POST /api/onboarding/staff            → Invite staff members (step 3)
  POST /api/onboarding/modules          → Select AI modules (step 4)
  POST /api/onboarding/complete         → Finalize + seed + mark done
  GET  /api/onboarding/checklist        → Post-launch checklist
"""

import uuid
import secrets
import logging
from datetime import datetime, date
from typing import Optional, List
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from core.database import get_db
from core.auth import get_current_user, hash_password
from models.user import User, UserRole
from models.onboarding import OnboardingSession, OnboardingStep, OnboardingSurface, OnboardingInvite
from models.domain import Facility, FacilityType, Member, MembershipTier

logger = logging.getLogger("nxs.onboarding")
router = APIRouter()

# ─── Schemas ─────────────────────────────────────────────────────────────────

class OrgInfoPayload(BaseModel):
    facility_name:       str  = Field(..., max_length=200)
    facility_type:       str  = Field(..., description="complex|court|dome|field|mixed")
    address:             str  = Field(..., max_length=300)
    city:                str  = Field(..., max_length=100)
    state:               str  = Field(..., max_length=50)
    zip_code:            str  = Field(..., max_length=20)
    phone:               str  = Field(..., max_length=30)
    website:             Optional[str] = None
    primary_sport:       str  = Field(default="multi-sport")
    annual_visitors_est: Optional[int] = None
    court_count:         Optional[int] = None
    turf_sqft_est:       Optional[int] = None


class SurfaceConfig(BaseModel):
    name:          str
    surface_type:  str    # "court" | "turf" | "field" | "ice" | "pool" | "track"
    dimensions:    Optional[str] = None
    capacity:      Optional[int] = None
    hourly_rate:   Optional[float] = None
    prime_rate:    Optional[float] = None
    is_indoor:     bool = True


class FacilitiesPayload(BaseModel):
    surfaces: List[SurfaceConfig] = Field(..., min_length=1, max_length=50)
    total_sqft: Optional[int] = None
    has_locker_rooms:  bool = False
    has_concessions:   bool = False
    has_pro_shop:      bool = False
    has_viewing_areas: bool = False
    parking_spaces:    Optional[int] = None


class StaffInvite(BaseModel):
    email:      EmailStr
    first_name: str
    last_name:  str
    role:       UserRole = UserRole.STAFF


class StaffPayload(BaseModel):
    invites: List[StaffInvite] = Field(..., max_length=20)


class ModuleSelection(BaseModel):
    tournament_scheduler: bool = True
    membership_ai:        bool = True
    court_turf_ai:        bool = True
    weather_ai:           bool = True
    waitlist_ai:          bool = True
    revenue_ai:           bool = True
    board_ai:             bool = False   # Foundation-specific
    foundation_ai:        bool = False   # 501c3-specific
    replay_ai:            bool = False   # Retail store add-on
    org_ai:               bool = False   # Multi-entity add-on


class CompletePayload(BaseModel):
    plan_tier:          str = Field(default="professional")
    accept_tos:         bool = Field(..., description="Must be true to complete")
    accept_privacy:     bool = Field(..., description="Must be true to complete")
    seed_demo_data:     bool = Field(default=False)
    go_live_date:       Optional[date] = None


class ChecklistItem(BaseModel):
    id:          str
    title:       str
    description: str
    category:    str
    done:        bool
    priority:    str     # "required" | "recommended" | "optional"
    action_url:  Optional[str] = None


# ─── Helpers ─────────────────────────────────────────────────────────────────

async def _get_session(db: AsyncSession, tenant_id: str) -> OnboardingSession:
    result = await db.execute(
        select(OnboardingSession).where(OnboardingSession.tenant_id == tenant_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        session = OnboardingSession(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            current_step=OnboardingStep.ORGANIZATION,
            completed=False,
        )
        db.add(session)
        await db.flush()
    return session


async def _send_invite_email(email: str, name: str, invite_token: str, facility_name: str):
    """Production hook — wire to SendGrid / Resend."""
    logger.info(
        f"[INVITE] → {name} <{email}> | Facility: {facility_name} | "
        f"Token: {invite_token[:12]}..."
    )
    # invite_url = f"https://app.sportai.io/accept-invite?token={invite_token}"
    # await email_client.send(email, template="staff_invite", context={...})


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.get("/status")
async def onboarding_status(
    user: User = Depends(get_current_user),
    db:   AsyncSession = Depends(get_db),
):
    session = await _get_session(db, str(user.tenant_id))
    steps = [
        {"step": "organization", "label": "Organization Info",     "done": session.org_complete,      "order": 1},
        {"step": "facilities",   "label": "Facility & Surfaces",   "done": session.facilities_complete,"order": 2},
        {"step": "staff",        "label": "Staff & Roles",         "done": session.staff_complete,     "order": 3},
        {"step": "modules",      "label": "AI Module Selection",   "done": session.modules_complete,   "order": 4},
        {"step": "billing",      "label": "Plan & Billing",        "done": session.billing_complete,   "order": 5},
        {"step": "complete",     "label": "Go Live",               "done": session.completed,          "order": 6},
    ]
    completed_count = sum(1 for s in steps if s["done"])
    return {
        "tenant_id":        str(user.tenant_id),
        "current_step":     session.current_step,
        "completed":        session.completed,
        "progress_pct":     round(completed_count / len(steps) * 100),
        "steps":            steps,
        "facility_name":    session.facility_name,
        "surface_count":    session.surface_count,
        "staff_invited":    session.staff_invited,
        "modules_enabled":  session.modules_enabled,
    }


@router.post("/organization")
async def save_organization(
    payload: OrgInfoPayload,
    user:    User = Depends(get_current_user),
    db:      AsyncSession = Depends(get_db),
):
    session = await _get_session(db, str(user.tenant_id))
    session.facility_name       = payload.facility_name
    session.facility_type       = payload.facility_type
    session.address             = payload.address
    session.city                = payload.city
    session.state               = payload.state
    session.zip_code            = payload.zip_code
    session.phone               = payload.phone
    session.website             = payload.website
    session.primary_sport       = payload.primary_sport
    session.annual_visitors_est = payload.annual_visitors_est
    session.org_complete        = True
    session.current_step        = OnboardingStep.FACILITIES
    await db.commit()
    logger.info(f"[ONBOARD] Org saved: {payload.facility_name} | tenant={user.tenant_id}")
    return {"status": "saved", "next_step": "facilities"}


@router.post("/facilities")
async def save_facilities(
    payload:    FacilitiesPayload,
    background: BackgroundTasks,
    user:       User = Depends(get_current_user),
    db:         AsyncSession = Depends(get_db),
):
    session = await _get_session(db, str(user.tenant_id))

    # Clear existing surfaces for this session
    existing = await db.execute(
        select(OnboardingSurface).where(OnboardingSurface.session_id == session.id)
    )
    for s in existing.scalars().all():
        await db.delete(s)

    # Save new surfaces
    for surf in payload.surfaces:
        db.add(OnboardingSurface(
            id=str(uuid.uuid4()),
            session_id=session.id,
            name=surf.name,
            surface_type=surf.surface_type,
            dimensions=surf.dimensions,
            capacity=surf.capacity,
            hourly_rate=Decimal(str(surf.hourly_rate)) if surf.hourly_rate else None,
            prime_rate=Decimal(str(surf.prime_rate)) if surf.prime_rate else None,
            is_indoor=surf.is_indoor,
        ))

    session.surface_count       = len(payload.surfaces)
    session.total_sqft          = payload.total_sqft
    session.amenities           = ",".join(filter(None, [
        "locker_rooms" if payload.has_locker_rooms else None,
        "concessions"  if payload.has_concessions  else None,
        "pro_shop"     if payload.has_pro_shop      else None,
        "viewing_areas" if payload.has_viewing_areas else None,
    ]))
    session.facilities_complete = True
    session.current_step        = OnboardingStep.STAFF
    await db.commit()
    return {"status": "saved", "surfaces_saved": len(payload.surfaces), "next_step": "staff"}


@router.post("/staff")
async def invite_staff(
    payload:    StaffPayload,
    background: BackgroundTasks,
    user:       User = Depends(get_current_user),
    db:         AsyncSession = Depends(get_db),
):
    session = await _get_session(db, str(user.tenant_id))
    invites_sent = []

    for invite in payload.invites:
        token = secrets.token_urlsafe(32)
        db.add(OnboardingInvite(
            id=str(uuid.uuid4()),
            session_id=session.id,
            email=invite.email,
            first_name=invite.first_name,
            last_name=invite.last_name,
            role=invite.role,
            invite_token=token,
            expires_at=datetime.utcnow().replace(hour=0, minute=0, second=0),
        ))
        background.add_task(
            _send_invite_email,
            invite.email,
            f"{invite.first_name} {invite.last_name}",
            token,
            session.facility_name or "your facility",
        )
        invites_sent.append(invite.email)

    session.staff_invited   = len(payload.invites)
    session.staff_complete  = True
    session.current_step    = OnboardingStep.MODULES
    await db.commit()
    return {"status": "invites_sent", "count": len(invites_sent), "emails": invites_sent, "next_step": "modules"}


@router.post("/modules")
async def select_modules(
    payload: ModuleSelection,
    user:    User = Depends(get_current_user),
    db:      AsyncSession = Depends(get_db),
):
    session = await _get_session(db, str(user.tenant_id))
    enabled = [k for k, v in payload.dict().items() if v]
    session.modules_enabled  = ",".join(enabled)
    session.modules_complete = True
    session.current_step     = OnboardingStep.BILLING
    await db.commit()
    return {"status": "saved", "modules_enabled": enabled, "count": len(enabled), "next_step": "billing"}


@router.post("/complete")
async def complete_onboarding(
    payload: CompletePayload,
    user:    User = Depends(get_current_user),
    db:      AsyncSession = Depends(get_db),
):
    if not payload.accept_tos or not payload.accept_privacy:
        raise HTTPException(400, "Must accept Terms of Service and Privacy Policy to proceed")

    session = await _get_session(db, str(user.tenant_id))
    if not session.org_complete or not session.facilities_complete:
        raise HTTPException(400, "Complete organization and facility setup before going live")

    session.billing_complete = True
    session.plan_tier        = payload.plan_tier
    session.completed        = True
    session.completed_at     = datetime.utcnow()
    session.current_step     = OnboardingStep.COMPLETE
    session.tos_accepted     = True
    session.go_live_date     = payload.go_live_date or date.today()
    await db.commit()

    logger.info(f"[ONBOARD] ✅ Complete: {session.facility_name} | plan={payload.plan_tier} | tenant={user.tenant_id}")
    return {
        "status":        "live",
        "facility_name": session.facility_name,
        "plan_tier":     payload.plan_tier,
        "go_live_date":  session.go_live_date.isoformat() if session.go_live_date else None,
        "dashboard_url": "/dashboard",
        "message":       f"🎉 {session.facility_name} is live on SportAI!",
    }


@router.get("/checklist", response_model=List[ChecklistItem])
async def post_launch_checklist(
    user: User = Depends(get_current_user),
    db:   AsyncSession = Depends(get_db),
):
    """Post-launch checklist — guides facility admin through first 30 days."""
    session = await _get_session(db, str(user.tenant_id))
    return [
        ChecklistItem(id="c1", title="Add your first bookings",        description="Import or manually add upcoming court/turf bookings so the AI has data to learn from.",       category="data",    done=False, priority="required",    action_url="/bookings"),
        ChecklistItem(id="c2", title="Import your member list",        description="Upload members via CSV or connect your existing platform to begin churn scoring.",            category="data",    done=False, priority="required",    action_url="/members"),
        ChecklistItem(id="c3", title="Configure surface pricing",      description="Set your base rate, prime rate, and off-peak rates for each surface the AI can optimize.",   category="setup",   done=bool(session.surface_count), priority="required", action_url="/court-turf"),
        ChecklistItem(id="c4", title="Seed waitlist configs",          description="Run the seed endpoint to set offer windows and priority rules for all 4 waitlist types.",     category="setup",   done=False, priority="required",    action_url="/waitlist"),
        ChecklistItem(id="c5", title="Create your first tournament",   description="Schedule an event so the AI Tournament Scheduler can generate brackets and projections.",     category="revenue", done=False, priority="recommended", action_url="/tournaments"),
        ChecklistItem(id="c6", title="Invite sponsors",                description="Add at least 3 sponsors to activate the Sponsor Exposure Analytics module.",                  category="revenue", done=False, priority="recommended", action_url="/sponsors"),
        ChecklistItem(id="c7", title="Run your first revenue snapshot", description="Save a baseline revenue snapshot so the AI Maximizer has a trend starting point.",           category="revenue", done=False, priority="recommended", action_url="/revenue-ai"),
        ChecklistItem(id="c8", title="Run membership AI batch score",  description="Score all active members for churn risk and upgrade potential.",                              category="ai",      done=False, priority="recommended", action_url="/membership-ai"),
        ChecklistItem(id="c9", title="Set up your API keys",           description="Create API keys for any external integrations (SportsKey, webhooks, etc.)",                  category="setup",   done=False, priority="optional",    action_url="/settings/api-keys"),
        ChecklistItem(id="c10", title="Configure Stripe webhooks",     description="Add your Stripe webhook endpoint to receive real-time billing events.",                       category="billing", done=False, priority="optional",    action_url="/settings/billing"),
        ChecklistItem(id="c11", title="Add your logo and brand colors", description="Personalize the platform with your facility's branding (Enterprise tier).",                  category="setup",   done=False, priority="optional",    action_url="/settings/branding"),
        ChecklistItem(id="c12", title="Review the AI narrative",       description="Read the AI Revenue Maximizer executive summary and share it with your board.",               category="ai",      done=False, priority="optional",    action_url="/revenue-ai"),
    ]
