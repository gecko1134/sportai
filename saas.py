"""
SportAI Suite — SaaS Platform Router

Handles multi-tenant onboarding, Stripe subscriptions, API key management,
and platform administration. This is the commercial layer that sits above
the NXS operational modules.

PRICING TIERS (Stripe Products)
  Starter      $299/mo   — 1 facility, core modules, 500 AI calls/mo, 5 users
  Professional $599/mo   — Multi-facility, ALL AI modules, 2,000 AI calls/mo, 20 users
  Enterprise   $1,499/mo — White-label, unlimited calls, unlimited users, SLA, priority support
  NXS Original Custom    — The actual NXS build (Nexus Domes Inc., partner pricing)

ENDPOINTS
  Public (no auth):
    POST /api/saas/signup              → Create tenant + first user + start trial
    GET  /api/saas/pricing             → Return plan details + Stripe price IDs
    POST /api/saas/webhook/stripe      → Stripe event handler

  Auth required:
    GET  /api/saas/me/tenant           → Current user's tenant info
    POST /api/saas/billing/portal      → Stripe Customer Portal link
    POST /api/saas/billing/subscribe   → Subscribe to a plan
    POST /api/saas/billing/cancel      → Cancel subscription
    GET  /api/saas/billing/usage       → AI usage this billing period

    GET  /api/saas/api-keys            → List tenant API keys
    POST /api/saas/api-keys            → Create new API key (raw key shown ONCE)
    DELETE /api/saas/api-keys/{id}     → Revoke API key

    GET  /api/saas/users               → List tenant users
    POST /api/saas/users/invite        → Invite user to tenant (sends email)
    PATCH /api/saas/users/{id}/role    → Change user role in tenant
    DELETE /api/saas/users/{id}        → Remove user from tenant

  Super-admin only (/api/saas/admin/*):
    GET  /api/saas/admin/tenants       → All tenants + MRR
    GET  /api/saas/admin/tenants/{id}  → Tenant detail
    PATCH /api/saas/admin/tenants/{id} → Update tenant plan/status
    GET  /api/saas/admin/mrr           → MRR dashboard
    POST /api/saas/admin/impersonate/{tenant_id} → Generate impersonation token
"""

from fastapi import APIRouter, Depends, HTTPException, Header, Request, status, BackgroundTasks
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, update
from pydantic import BaseModel, Field, EmailStr
from datetime import datetime, timedelta, timezone, date
from decimal import Decimal
from typing import Optional
import hashlib
import secrets
import string
import uuid
import json
import stripe

from core.database import get_db
from core.auth import get_current_user, require_role, hash_password, create_access_token, verify_password
from core.config import settings
from models.user import User, UserRole, Tenant, TenantUser, APIKey, APIKeyScope, PlanTier, TenantStatus, UsageEvent

router = APIRouter()

# ── Stripe setup ──────────────────────────────────────────────────────────────

stripe.api_key = settings.STRIPE_SECRET_KEY

# Plan configuration — set your Stripe Price IDs here
PLANS = {
    PlanTier.STARTER: {
        "name":              "Starter",
        "price_monthly":     299_00,      # cents
        "price_annual":      2_990_00,    # cents (2 months free)
        "stripe_price_monthly": "",       # set: price_XXXX from Stripe dashboard
        "stripe_price_annual":  "",
        "max_users":         5,
        "max_facilities":    1,
        "max_ai_calls":      500,
        "features": [
            "1 facility",
            "Core booking & scheduling",
            "Basic analytics",
            "500 AI calls/month",
            "5 team members",
            "Email support",
        ],
        "modules": ["bookings", "members", "events", "facilities", "reports"],
    },
    PlanTier.PROFESSIONAL: {
        "name":              "Professional",
        "price_monthly":     599_00,
        "price_annual":      5_990_00,
        "stripe_price_monthly": "",
        "stripe_price_annual":  "",
        "max_users":         20,
        "max_facilities":    5,
        "max_ai_calls":      2000,
        "features": [
            "Up to 5 facilities",
            "ALL AI modules (8 modules)",
            "Tournament Scheduler AI",
            "Court & Turf AI + Heatmap",
            "Membership AI + Churn Scoring",
            "Replay AI + Activity Feed",
            "Board & Committee AI",
            "Weather AI",
            "2,000 AI calls/month",
            "20 team members",
            "API access",
            "Priority support",
        ],
        "modules": ["all"],
    },
    PlanTier.ENTERPRISE: {
        "name":              "Enterprise",
        "price_monthly":     1_499_00,
        "price_annual":      14_990_00,
        "stripe_price_monthly": "",
        "stripe_price_annual":  "",
        "max_users":         -1,         # unlimited
        "max_facilities":    -1,
        "max_ai_calls":      -1,         # unlimited
        "features": [
            "Unlimited facilities",
            "Unlimited AI calls",
            "Unlimited team members",
            "White-label branding",
            "Custom domain",
            "Business Plan AI builder",
            "Org Structure & NGP Development AI",
            "Foundation AI (501c3 module)",
            "Dedicated onboarding",
            "SLA guarantee",
            "Slack / dedicated support channel",
            "Custom contract",
        ],
        "modules": ["all", "white_label", "org_ai", "foundation_ai"],
    },
}

TRIAL_DAYS = 14

# ── Helper functions ──────────────────────────────────────────────────────────

def _generate_api_key() -> tuple[str, str, str]:
    """Returns (raw_key, key_hash, key_prefix)."""
    raw = "sk_live_" + secrets.token_urlsafe(32)
    key_hash   = hashlib.sha256(raw.encode()).hexdigest()
    key_prefix = raw[:16] + "..."
    return raw, key_hash, key_prefix


def _hash_api_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


async def _get_tenant_from_api_key(db: AsyncSession, raw_key: str) -> Optional[tuple[Tenant, APIKey]]:
    """Validate an API key and return its tenant. Updates last_used_at."""
    key_hash = _hash_api_key(raw_key)
    r = await db.execute(
        select(APIKey).where(
            and_(APIKey.key_hash == key_hash, APIKey.is_active == True)
        )
    )
    api_key = r.scalar_one_or_none()
    if not api_key:
        return None
    if api_key.expires_at and api_key.expires_at < datetime.now(timezone.utc):
        return None

    tenant = await db.get(Tenant, api_key.tenant_id)
    if not tenant or not tenant.is_active or tenant.status not in (TenantStatus.ACTIVE, TenantStatus.TRIAL):
        return None

    # Update usage
    api_key.last_used_at = datetime.now(timezone.utc)
    api_key.calls_total  = (api_key.calls_total or 0) + 1
    api_key.calls_today  = (api_key.calls_today or 0) + 1
    await db.flush()
    return tenant, api_key


async def _get_current_tenant(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Tenant:
    """Get the tenant for the currently authenticated user."""
    r = await db.execute(
        select(TenantUser).where(TenantUser.user_id == current_user.id)
    )
    membership = r.scalar_one_or_none()
    if not membership:
        raise HTTPException(status_code=403, detail="User has no tenant. Contact your administrator.")
    tenant = await db.get(Tenant, membership.tenant_id)
    if not tenant or not tenant.is_active:
        raise HTTPException(status_code=403, detail="Tenant account inactive or suspended.")
    return tenant


async def _require_superadmin(current_user: User = Depends(get_current_user)) -> User:
    if not getattr(current_user, 'is_superadmin', False):
        raise HTTPException(status_code=403, detail="Super-admin access required.")
    return current_user


def _tenant_plan_limits(tenant: Tenant) -> dict:
    plan_cfg = PLANS.get(tenant.plan, PLANS[PlanTier.STARTER])
    return {
        "max_users":        tenant.max_users,
        "max_facilities":   tenant.max_facilities,
        "max_ai_calls":     tenant.max_ai_calls_month,
        "ai_calls_used":    tenant.ai_calls_this_month,
        "ai_calls_remaining": max(0, (tenant.max_ai_calls_month or 0) - (tenant.ai_calls_this_month or 0))
            if tenant.max_ai_calls_month != -1 else -1,
    }

# ── Schemas ───────────────────────────────────────────────────────────────────

class SignupRequest(BaseModel):
    org_name:       str            = Field(..., min_length=2, max_length=255)
    facility_name:  Optional[str]  = None
    facility_address: Optional[str]= None
    admin_email:    EmailStr
    admin_name:     str            = Field(..., min_length=1, max_length=255)
    password:       str            = Field(..., min_length=8)
    plan:           PlanTier       = PlanTier.STARTER
    phone:          Optional[str]  = None

class SignupResponse(BaseModel):
    tenant_id:    str
    tenant_slug:  str
    user_id:      str
    access_token: str
    token_type:   str = "bearer"
    trial_ends_at: str
    plan:         PlanTier
    message:      str

class TenantResponse(BaseModel):
    id: str; org_name: str; slug: str; plan: PlanTier; status: TenantStatus
    admin_email: str; facility_name: Optional[str]; facility_address: Optional[str]
    max_users: int; max_facilities: int; max_ai_calls_month: int
    ai_calls_this_month: int; trial_ends_at: Optional[str]
    current_period_end: Optional[str]; white_label: bool
    logo_url: Optional[str]; primary_color: Optional[str]
    stripe_customer_id: Optional[str]; created_at: str
    model_config = {"from_attributes": True}

class APIKeyCreate(BaseModel):
    name:       str           = Field(..., min_length=1, max_length=255)
    scope:      APIKeyScope   = APIKeyScope.FULL
    expires_in_days: Optional[int] = None
    notes:      Optional[str] = None

class APIKeyResponse(BaseModel):
    id: str; name: str; key_prefix: str; scope: APIKeyScope
    is_active: bool; calls_total: int; calls_today: int
    last_used_at: Optional[str]; expires_at: Optional[str]
    created_at: str
    model_config = {"from_attributes": True}

class APIKeyCreatedResponse(APIKeyResponse):
    raw_key: str  # Only shown once

class InviteUserRequest(BaseModel):
    email:    EmailStr
    name:     str        = Field(..., min_length=1, max_length=255)
    role:     UserRole   = UserRole.STAFF
    password: str        = Field(..., min_length=8)  # temp password, user should change

class UserRoleUpdate(BaseModel):
    role: UserRole

class SubscribeRequest(BaseModel):
    plan:     PlanTier
    annual:   bool = False  # annual billing = 2 months free

class TenantUpdate(BaseModel):
    plan:         Optional[PlanTier]     = None
    status:       Optional[TenantStatus] = None
    max_users:    Optional[int]          = None
    max_facilities: Optional[int]        = None
    max_ai_calls_month: Optional[int]    = None
    white_label:  Optional[bool]         = None
    notes:        Optional[str]          = None

class TenantAdminResponse(TenantResponse):
    stripe_subscription_id: Optional[str]
    monthly_price_cents: Optional[int]
    user_count: int = 0
    api_key_count: int = 0
    ai_calls_this_month: int = 0

class MRRDashboard(BaseModel):
    total_tenants:  int
    active_tenants: int
    trial_tenants:  int
    monthly_mrr_cents: int
    annual_arr_cents: int
    by_plan: dict
    recent_signups: list

# ── Public routes ─────────────────────────────────────────────────────────────

@router.get("/pricing")
async def get_pricing():
    """Public pricing page data."""
    return {
        "plans": [
            {
                "tier":      tier.value,
                "name":      cfg["name"],
                "price_monthly": cfg["price_monthly"] / 100,
                "price_annual":  cfg["price_annual"] / 100,
                "features":  cfg["features"],
                "max_users": cfg["max_users"],
                "max_ai_calls": cfg["max_ai_calls"],
                "popular":   tier == PlanTier.PROFESSIONAL,
            }
            for tier, cfg in PLANS.items()
            if tier != PlanTier.NXS_ORIGINAL
        ],
        "trial_days": TRIAL_DAYS,
        "trial_message": f"Start your {TRIAL_DAYS}-day free trial. No credit card required.",
    }


@router.post("/signup", response_model=SignupResponse, status_code=status.HTTP_201_CREATED)
async def signup(req: SignupRequest, db: AsyncSession = Depends(get_db)):
    """
    Create a new tenant + admin user and start a free trial.
    No credit card required for trial. Stripe customer is created
    but no charge until trial ends.
    """
    # Check email uniqueness
    existing = await db.execute(select(User).where(User.email == req.admin_email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    # Generate slug from org_name
    import re
    base_slug = re.sub(r'[^a-z0-9]+', '-', req.org_name.lower()).strip('-')[:50]
    slug = base_slug
    i = 1
    while True:
        exists = await db.execute(select(Tenant).where(Tenant.slug == slug))
        if not exists.scalar_one_or_none():
            break
        slug = f"{base_slug}-{i}"
        i += 1

    plan_cfg = PLANS.get(req.plan, PLANS[PlanTier.STARTER])
    trial_end = datetime.now(timezone.utc) + timedelta(days=TRIAL_DAYS)

    # Create Stripe customer (no charge yet)
    stripe_customer_id = None
    if settings.STRIPE_SECRET_KEY:
        try:
            customer = stripe.Customer.create(
                email=req.admin_email,
                name=req.org_name,
                metadata={"plan": req.plan.value, "slug": slug},
            )
            stripe_customer_id = customer.id
        except Exception:
            pass  # Continue without Stripe — will retry on subscribe

    # Create tenant
    tenant = Tenant(
        id=str(uuid.uuid4()), org_name=req.org_name, slug=slug,
        admin_email=req.admin_email, admin_name=req.admin_name, phone=req.phone,
        plan=req.plan, status=TenantStatus.TRIAL,
        stripe_customer_id=stripe_customer_id,
        trial_ends_at=trial_end,
        max_users=plan_cfg["max_users"],
        max_facilities=plan_cfg["max_facilities"],
        max_ai_calls_month=plan_cfg["max_ai_calls"],
        facility_name=req.facility_name, facility_address=req.facility_address,
        is_active=True,
    )
    db.add(tenant)
    await db.flush()

    # Create admin user
    user = User(
        id=str(uuid.uuid4()), email=req.admin_email, display_name=req.admin_name,
        hashed_pw=hash_password(req.password), role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    # Link user → tenant as owner
    membership = TenantUser(
        id=str(uuid.uuid4()), tenant_id=tenant.id, user_id=user.id,
        role=UserRole.ADMIN, is_owner=True,
    )
    db.add(membership)
    await db.flush()

    # Generate default API key
    raw_key, key_hash, key_prefix = _generate_api_key()
    default_key = APIKey(
        id=str(uuid.uuid4()), tenant_id=tenant.id, name="Default API Key",
        key_hash=key_hash, key_prefix=key_prefix, scope=APIKeyScope.FULL,
        created_by=user.email, is_active=True,
    )
    db.add(default_key)
    await db.flush()

    # Issue JWT
    access_token = create_access_token({"sub": user.id, "tenant_id": tenant.id})

    return SignupResponse(
        tenant_id=tenant.id, tenant_slug=slug, user_id=user.id,
        access_token=access_token, trial_ends_at=trial_end.isoformat(),
        plan=req.plan,
        message=f"Welcome to SportAI Suite! Your {TRIAL_DAYS}-day trial has started. Your default API key: {raw_key}",
    )


# ── Stripe Webhooks ───────────────────────────────────────────────────────────

@router.post("/webhook/stripe", status_code=200)
async def stripe_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
    stripe_signature: str = Header(None, alias="stripe-signature"),
):
    """Handle Stripe subscription lifecycle events."""
    payload = await request.body()
    if not settings.STRIPE_WEBHOOK_SECRET or not stripe_signature:
        raise HTTPException(status_code=400, detail="Webhook signature required in production")

    try:
        event = stripe.Webhook.construct_event(payload, stripe_signature, settings.STRIPE_WEBHOOK_SECRET)
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid Stripe signature")

    event_type = event["type"]
    data = event["data"]["object"]

    if event_type == "customer.subscription.created":
        # Subscription activated
        cid = data.get("customer")
        r = await db.execute(select(Tenant).where(Tenant.stripe_customer_id == cid))
        tenant = r.scalar_one_or_none()
        if tenant:
            tenant.stripe_subscription_id = data["id"]
            tenant.stripe_price_id        = data["items"]["data"][0]["price"]["id"]
            tenant.status                 = TenantStatus.ACTIVE
            tenant.current_period_end     = datetime.fromtimestamp(data["current_period_end"], tz=timezone.utc)
            await db.flush()

    elif event_type == "invoice.paid":
        cid = data.get("customer")
        r = await db.execute(select(Tenant).where(Tenant.stripe_customer_id == cid))
        tenant = r.scalar_one_or_none()
        if tenant:
            tenant.status              = TenantStatus.ACTIVE
            tenant.current_period_end  = datetime.fromtimestamp(
                data.get("lines", {}).get("data", [{}])[0].get("period", {}).get("end", 0), tz=timezone.utc
            )
            tenant.ai_calls_this_month = 0  # Reset monthly counter on new billing period
            await db.flush()

    elif event_type == "invoice.payment_failed":
        cid = data.get("customer")
        r = await db.execute(select(Tenant).where(Tenant.stripe_customer_id == cid))
        tenant = r.scalar_one_or_none()
        if tenant:
            tenant.status = TenantStatus.PAST_DUE
            await db.flush()

    elif event_type in ("customer.subscription.deleted", "customer.subscription.canceled"):
        sid = data.get("id")
        r = await db.execute(select(Tenant).where(Tenant.stripe_subscription_id == sid))
        tenant = r.scalar_one_or_none()
        if tenant:
            tenant.status = TenantStatus.CANCELLED
            await db.flush()

    elif event_type == "customer.subscription.updated":
        sid = data.get("id")
        r = await db.execute(select(Tenant).where(Tenant.stripe_subscription_id == sid))
        tenant = r.scalar_one_or_none()
        if tenant and data.get("cancel_at_period_end"):
            tenant.status = TenantStatus.PAUSED

    return {"received": True, "event": event_type}


# ── Tenant management ─────────────────────────────────────────────────────────

@router.get("/me/tenant", response_model=TenantResponse)
async def get_my_tenant(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _get_current_tenant(current_user, db)
    return TenantResponse(
        id=tenant.id, org_name=tenant.org_name, slug=tenant.slug,
        plan=tenant.plan, status=tenant.status, admin_email=tenant.admin_email,
        facility_name=tenant.facility_name, facility_address=tenant.facility_address,
        max_users=tenant.max_users, max_facilities=tenant.max_facilities,
        max_ai_calls_month=tenant.max_ai_calls_month,
        ai_calls_this_month=tenant.ai_calls_this_month,
        trial_ends_at=tenant.trial_ends_at.isoformat() if tenant.trial_ends_at else None,
        current_period_end=tenant.current_period_end.isoformat() if tenant.current_period_end else None,
        white_label=tenant.white_label, logo_url=tenant.logo_url,
        primary_color=tenant.primary_color,
        stripe_customer_id=tenant.stripe_customer_id,
        created_at=tenant.created_at.isoformat(),
    )


# ── Billing ───────────────────────────────────────────────────────────────────

@router.post("/billing/portal")
async def billing_portal(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Return a Stripe Customer Portal URL for the tenant."""
    tenant = await _get_current_tenant(current_user, db)
    if not tenant.stripe_customer_id:
        raise HTTPException(status_code=400, detail="No Stripe customer on file. Complete a subscription first.")
    if not settings.STRIPE_SECRET_KEY:
        return {"url": "/settings/billing", "note": "Stripe not configured — dev mode"}
    session = stripe.billing_portal.Session.create(
        customer=tenant.stripe_customer_id,
        return_url=f"https://app.sportaisuite.com/settings/billing",
    )
    return {"url": session.url}


@router.post("/billing/subscribe")
async def subscribe(
    req: SubscribeRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Create or update a Stripe subscription checkout session."""
    tenant = await _get_current_tenant(current_user, db)
    plan_cfg = PLANS.get(req.plan)
    if not plan_cfg:
        raise HTTPException(status_code=400, detail="Invalid plan")

    price_id = plan_cfg["stripe_price_annual"] if req.annual else plan_cfg["stripe_price_monthly"]
    if not price_id:
        return {
            "message": "Stripe price ID not configured yet. Contact us at sales@sportaisuite.com",
            "plan": req.plan.value,
            "price": (plan_cfg["price_annual"] if req.annual else plan_cfg["price_monthly"]) / 100,
        }

    # Ensure Stripe customer exists
    if not tenant.stripe_customer_id and settings.STRIPE_SECRET_KEY:
        customer = stripe.Customer.create(email=tenant.admin_email, name=tenant.org_name)
        tenant.stripe_customer_id = customer.id
        await db.flush()

    if not settings.STRIPE_SECRET_KEY:
        return {"message": "Stripe not configured — dev mode", "plan": req.plan.value}

    session = stripe.checkout.Session.create(
        customer=tenant.stripe_customer_id,
        payment_method_types=["card"],
        line_items=[{"price": price_id, "quantity": 1}],
        mode="subscription",
        success_url=f"https://app.sportaisuite.com/settings/billing?success=1",
        cancel_url=f"https://app.sportaisuite.com/pricing",
        subscription_data={"metadata": {"tenant_id": tenant.id}},
    )
    return {"checkout_url": session.url}


@router.post("/billing/cancel")
async def cancel_subscription(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Cancel at period end (keeps access until current_period_end)."""
    tenant = await _get_current_tenant(current_user, db)
    if not tenant.stripe_subscription_id:
        raise HTTPException(status_code=400, detail="No active subscription")
    if settings.STRIPE_SECRET_KEY:
        stripe.Subscription.modify(tenant.stripe_subscription_id, cancel_at_period_end=True)
    tenant.status = TenantStatus.PAUSED
    await db.flush()
    return {"message": "Subscription will cancel at end of current period", "period_end": str(tenant.current_period_end)}


@router.get("/billing/usage")
async def billing_usage(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _get_current_tenant(current_user, db)
    limits = _tenant_plan_limits(tenant)
    month_start = date.today().replace(day=1)
    recent_r = await db.execute(
        select(UsageEvent).where(
            and_(UsageEvent.tenant_id == tenant.id, UsageEvent.created_at >= month_start)
        ).order_by(UsageEvent.created_at.desc()).limit(20)
    )
    recent = recent_r.scalars().all()
    return {
        "plan":             tenant.plan.value,
        "status":           tenant.status.value,
        "trial_ends_at":    tenant.trial_ends_at.isoformat() if tenant.trial_ends_at else None,
        "period_end":       tenant.current_period_end.isoformat() if tenant.current_period_end else None,
        "usage":            limits,
        "recent_calls":     [{"endpoint": e.endpoint, "model": e.model, "at": e.created_at.isoformat()} for e in recent[:10]],
    }


# ── API Keys ──────────────────────────────────────────────────────────────────

@router.get("/api-keys", response_model=list[APIKeyResponse])
async def list_api_keys(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _get_current_tenant(current_user, db)
    r = await db.execute(
        select(APIKey).where(APIKey.tenant_id == tenant.id).order_by(APIKey.created_at.desc())
    )
    keys = r.scalars().all()
    return [
        APIKeyResponse(
            id=k.id, name=k.name, key_prefix=k.key_prefix, scope=k.scope,
            is_active=k.is_active, calls_total=k.calls_total or 0,
            calls_today=k.calls_today or 0,
            last_used_at=k.last_used_at.isoformat() if k.last_used_at else None,
            expires_at=k.expires_at.isoformat() if k.expires_at else None,
            created_at=k.created_at.isoformat(),
        )
        for k in keys
    ]


@router.post("/api-keys", response_model=APIKeyCreatedResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    req: APIKeyCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Create a new API key. The raw key is shown ONCE in this response."""
    tenant = await _get_current_tenant(current_user, db)
    raw_key, key_hash, key_prefix = _generate_api_key()
    expires = None
    if req.expires_in_days:
        expires = datetime.now(timezone.utc) + timedelta(days=req.expires_in_days)

    key = APIKey(
        id=str(uuid.uuid4()), tenant_id=tenant.id, name=req.name,
        key_hash=key_hash, key_prefix=key_prefix, scope=req.scope,
        is_active=True, calls_total=0, calls_today=0,
        expires_at=expires, created_by=current_user.email, notes=req.notes,
    )
    db.add(key)
    await db.flush()

    return APIKeyCreatedResponse(
        id=key.id, name=key.name, key_prefix=key_prefix, scope=key.scope,
        is_active=True, calls_total=0, calls_today=0,
        last_used_at=None, expires_at=expires.isoformat() if expires else None,
        created_at=key.created_at.isoformat(),
        raw_key=raw_key,
    )


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_api_key(
    key_id: str,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _get_current_tenant(current_user, db)
    k = await db.get(APIKey, key_id)
    if not k or k.tenant_id != tenant.id:
        raise HTTPException(status_code=404, detail="API key not found")
    k.is_active = False
    await db.flush()


# ── User management ───────────────────────────────────────────────────────────

@router.get("/users")
async def list_users(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _get_current_tenant(current_user, db)
    r = await db.execute(
        select(TenantUser, User)
        .join(User, TenantUser.user_id == User.id)
        .where(TenantUser.tenant_id == tenant.id)
        .order_by(TenantUser.joined_at.desc())
    )
    return [
        {"id": u.id, "email": u.email, "display_name": u.display_name,
         "role": m.role.value, "is_owner": m.is_owner, "is_active": u.is_active,
         "joined_at": m.joined_at.isoformat()}
        for m, u in r.all()
    ]


@router.post("/users/invite", status_code=status.HTTP_201_CREATED)
async def invite_user(
    req: InviteUserRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _get_current_tenant(current_user, db)

    # Check user limit
    count_r = await db.execute(select(func.count(TenantUser.id)).where(TenantUser.tenant_id == tenant.id))
    current_count = count_r.scalar() or 0
    if tenant.max_users != -1 and current_count >= tenant.max_users:
        raise HTTPException(status_code=403, detail=f"User limit reached ({tenant.max_users}). Upgrade your plan.")

    # Create or find user
    existing_r = await db.execute(select(User).where(User.email == req.email))
    user = existing_r.scalar_one_or_none()
    if not user:
        user = User(
            id=str(uuid.uuid4()), email=req.email, display_name=req.name,
            hashed_pw=hash_password(req.password), role=req.role, is_active=True,
        )
        db.add(user)
        await db.flush()

    # Check not already in tenant
    existing_m = await db.execute(
        select(TenantUser).where(and_(TenantUser.tenant_id == tenant.id, TenantUser.user_id == user.id))
    )
    if existing_m.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="User already a member of this tenant.")

    membership = TenantUser(
        id=str(uuid.uuid4()), tenant_id=tenant.id, user_id=user.id,
        role=req.role, is_owner=False, invited_by=current_user.email,
    )
    db.add(membership)
    await db.flush()

    return {"message": f"{req.email} added to {tenant.org_name}", "user_id": user.id, "role": req.role.value}


@router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: str, req: UserRoleUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _get_current_tenant(current_user, db)
    r = await db.execute(
        select(TenantUser).where(and_(TenantUser.tenant_id == tenant.id, TenantUser.user_id == user_id))
    )
    m = r.scalar_one_or_none()
    if not m:
        raise HTTPException(status_code=404, detail="User not in this tenant")
    if m.is_owner:
        raise HTTPException(status_code=400, detail="Cannot change owner's role")
    m.role = req.role
    await db.flush()
    return {"message": "Role updated", "user_id": user_id, "role": req.role.value}


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_user(
    user_id: str,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _get_current_tenant(current_user, db)
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot remove yourself")
    r = await db.execute(
        select(TenantUser).where(and_(TenantUser.tenant_id == tenant.id, TenantUser.user_id == user_id))
    )
    m = r.scalar_one_or_none()
    if not m:
        raise HTTPException(status_code=404, detail="User not in this tenant")
    if m.is_owner:
        raise HTTPException(status_code=400, detail="Cannot remove tenant owner")
    await db.delete(m)
    await db.flush()


# ── Super-Admin routes ────────────────────────────────────────────────────────

@router.get("/admin/mrr", response_model=MRRDashboard)
async def admin_mrr(
    current_user: User = Depends(_require_superadmin),
    db: AsyncSession = Depends(get_db),
):
    """Platform MRR dashboard for SportAI Suite operators."""
    r = await db.execute(select(Tenant).where(Tenant.is_active == True))
    tenants = r.scalars().all()

    active   = [t for t in tenants if t.status == TenantStatus.ACTIVE]
    trials   = [t for t in tenants if t.status == TenantStatus.TRIAL]

    plan_counts: dict[str, dict] = {}
    total_mrr = 0
    for t in active:
        p = t.plan.value
        if p not in plan_counts:
            plan_counts[p] = {"count": 0, "mrr": 0}
        plan_counts[p]["count"] += 1
        if t.monthly_price_cents:
            total_mrr += t.monthly_price_cents
            plan_counts[p]["mrr"] += t.monthly_price_cents

    recent_10 = sorted(tenants, key=lambda t: t.created_at, reverse=True)[:10]

    return MRRDashboard(
        total_tenants=len(tenants),
        active_tenants=len(active),
        trial_tenants=len(trials),
        monthly_mrr_cents=total_mrr,
        annual_arr_cents=total_mrr * 12,
        by_plan=plan_counts,
        recent_signups=[{"org": t.org_name, "plan": t.plan.value, "status": t.status.value, "created": t.created_at.isoformat()} for t in recent_10],
    )


@router.get("/admin/tenants")
async def admin_list_tenants(
    current_user: User = Depends(_require_superadmin),
    db: AsyncSession = Depends(get_db),
):
    r = await db.execute(select(Tenant).order_by(Tenant.created_at.desc()))
    tenants = r.scalars().all()
    user_counts_r = await db.execute(
        select(TenantUser.tenant_id, func.count(TenantUser.id)).group_by(TenantUser.tenant_id)
    )
    user_map = {r[0]: r[1] for r in user_counts_r.all()}
    return [
        {
            "id": t.id, "org_name": t.org_name, "slug": t.slug,
            "plan": t.plan.value, "status": t.status.value,
            "admin_email": t.admin_email, "created_at": t.created_at.isoformat(),
            "user_count": user_map.get(t.id, 0),
            "ai_calls_this_month": t.ai_calls_this_month,
            "monthly_price_cents": t.monthly_price_cents,
            "trial_ends_at": t.trial_ends_at.isoformat() if t.trial_ends_at else None,
        }
        for t in tenants
    ]


@router.patch("/admin/tenants/{tenant_id}")
async def admin_update_tenant(
    tenant_id: str, req: TenantUpdate,
    current_user: User = Depends(_require_superadmin),
    db: AsyncSession = Depends(get_db),
):
    t = await db.get(Tenant, tenant_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tenant not found")
    for k, v in req.model_dump(exclude_none=True).items():
        setattr(t, k, v)
    if req.plan:
        plan_cfg = PLANS.get(req.plan, PLANS[PlanTier.STARTER])
        t.max_users          = plan_cfg["max_users"]
        t.max_facilities     = plan_cfg["max_facilities"]
        t.max_ai_calls_month = plan_cfg["max_ai_calls"]
    await db.flush()
    return {"message": "Tenant updated", "tenant_id": tenant_id}


@router.post("/admin/impersonate/{tenant_id}")
async def admin_impersonate(
    tenant_id: str,
    current_user: User = Depends(_require_superadmin),
    db: AsyncSession = Depends(get_db),
):
    """Generate a short-lived token scoped to another tenant (for support/debugging)."""
    t = await db.get(Tenant, tenant_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tenant not found")
    r = await db.execute(
        select(TenantUser).where(and_(TenantUser.tenant_id == tenant_id, TenantUser.is_owner == True))
    )
    owner_membership = r.scalar_one_or_none()
    if not owner_membership:
        raise HTTPException(status_code=404, detail="No owner found for tenant")
    token = create_access_token(
        {"sub": owner_membership.user_id, "tenant_id": tenant_id, "impersonated_by": current_user.id},
        expires_delta=timedelta(hours=1),
    )
    return {"token": token, "expires_in": "1 hour", "tenant": t.org_name}
