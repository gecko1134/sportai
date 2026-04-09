"""
Database models — User and role definitions.
All other models import Base from core.database.
"""

import uuid
import enum
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, Enum as SAEnum, func
from sqlalchemy.orm import Mapped, mapped_column
from core.database import Base


class UserRole(str, enum.Enum):
    PUBLIC   = "public"
    MEMBER   = "member"
    SPONSOR  = "sponsor"
    INVESTOR = "investor"
    STAFF    = "staff"
    ADMIN    = "admin"


class User(Base):
    __tablename__ = "users"

    id:           Mapped[str]      = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email:        Mapped[str]      = mapped_column(String(255), unique=True, index=True, nullable=False)
    display_name: Mapped[str]      = mapped_column(String(255), nullable=False)
    hashed_pw:    Mapped[str]      = mapped_column(String(255), nullable=False)
    role:         Mapped[UserRole] = mapped_column(SAEnum(UserRole), default=UserRole.MEMBER, nullable=False)
    is_active:    Mapped[bool]     = mapped_column(Boolean, default=True)
    created_at:   Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_login:   Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)


# ── SaaS Multi-Tenant Models ──────────────────────────────────────────────────

import enum as stdlib_enum
from sqlalchemy import Integer, Text, Numeric, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from decimal import Decimal


class PlanTier(str, enum.Enum):
    STARTER      = "starter"       # $299/mo — 1 facility, core modules
    PROFESSIONAL = "professional"  # $599/mo — multi-facility, all AI modules
    ENTERPRISE   = "enterprise"    # $1,499/mo — white-label, unlimited, priority support
    NXS_ORIGINAL = "nxs_original"  # The actual NXS build — internal / partner pricing
    CUSTOM       = "custom"        # Negotiated enterprise deal


class TenantStatus(str, enum.Enum):
    TRIAL    = "trial"      # 14-day free trial
    ACTIVE   = "active"     # Paying subscriber
    PAST_DUE = "past_due"   # Payment failed
    PAUSED   = "paused"     # Voluntarily paused
    CANCELLED= "cancelled"  # Churned
    SUSPENDED= "suspended"  # Violating terms


class Tenant(Base):
    """
    A tenant = one organization / sports facility buying the software.
    All operational data (bookings, members, tournaments, etc.) is
    scoped to a tenant_id for full data isolation.
    """
    __tablename__ = "tenants"

    id:                  Mapped[str]          = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    # Identity
    org_name:            Mapped[str]          = mapped_column(String(255), nullable=False)
    slug:                Mapped[str]          = mapped_column(String(100), nullable=False, unique=True, index=True)
    domain:              Mapped[str]          = mapped_column(String(255), nullable=True)    # custom domain
    # Contact
    admin_email:         Mapped[str]          = mapped_column(String(255), nullable=False)
    admin_name:          Mapped[str]          = mapped_column(String(255), nullable=True)
    phone:               Mapped[str]          = mapped_column(String(30), nullable=True)
    # Billing
    plan:                Mapped[PlanTier]     = mapped_column(SAEnum(PlanTier), default=PlanTier.TRIAL)
    status:              Mapped[TenantStatus] = mapped_column(SAEnum(TenantStatus), default=TenantStatus.TRIAL)
    stripe_customer_id:  Mapped[str]          = mapped_column(String(255), nullable=True, index=True)
    stripe_subscription_id: Mapped[str]       = mapped_column(String(255), nullable=True, index=True)
    stripe_price_id:     Mapped[str]          = mapped_column(String(255), nullable=True)
    monthly_price_cents: Mapped[int]          = mapped_column(Integer, nullable=True)
    # Trial
    trial_ends_at:       Mapped[datetime]     = mapped_column(DateTime(timezone=True), nullable=True)
    # Usage limits (per plan)
    max_users:           Mapped[int]          = mapped_column(Integer, default=5)
    max_facilities:      Mapped[int]          = mapped_column(Integer, default=1)
    max_ai_calls_month:  Mapped[int]          = mapped_column(Integer, default=500)
    ai_calls_this_month: Mapped[int]          = mapped_column(Integer, default=0)
    # Branding (Enterprise)
    logo_url:            Mapped[str]          = mapped_column(String(500), nullable=True)
    primary_color:       Mapped[str]          = mapped_column(String(20), nullable=True)  # hex
    white_label:         Mapped[bool]         = mapped_column(Boolean, default=False)
    # Facility info
    facility_name:       Mapped[str]          = mapped_column(String(255), nullable=True)
    facility_address:    Mapped[str]          = mapped_column(Text, nullable=True)
    facility_sqft:       Mapped[int]          = mapped_column(Integer, nullable=True)
    # Meta
    notes:               Mapped[str]          = mapped_column(Text, nullable=True)
    is_active:           Mapped[bool]         = mapped_column(Boolean, default=True)
    created_at:          Mapped[datetime]     = mapped_column(DateTime(timezone=True), server_default=func.now())
    current_period_end:  Mapped[datetime]     = mapped_column(DateTime(timezone=True), nullable=True)

    users:    "list[TenantUser]"  # relationship defined below
    api_keys: "list[APIKey]"


class TenantUser(Base):
    """
    Many-to-many: Users can belong to multiple tenants (agency model).
    Each membership has its own role within that tenant.
    """
    __tablename__ = "tenant_users"
    __table_args__ = (UniqueConstraint("tenant_id", "user_id", name="uq_tenant_user"),)

    id:        Mapped[str]      = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str]      = mapped_column(String, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    user_id:   Mapped[str]      = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role:      Mapped[UserRole] = mapped_column(SAEnum(UserRole), default=UserRole.MEMBER)
    is_owner:  Mapped[bool]     = mapped_column(Boolean, default=False)
    invited_by:Mapped[str]      = mapped_column(String(255), nullable=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class APIKeyScope(str, enum.Enum):
    READ_ONLY  = "read_only"   # GET endpoints only
    FULL       = "full"        # All endpoints
    WEBHOOKS   = "webhooks"    # Webhook receiver only
    ANALYTICS  = "analytics"   # Analytics + reports only


class APIKey(Base):
    """
    Tenant API keys for programmatic / integration access.
    Key is stored hashed. The raw key is shown ONCE at creation.
    """
    __tablename__ = "api_keys"

    id:           Mapped[str]        = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id:    Mapped[str]        = mapped_column(String, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    name:         Mapped[str]        = mapped_column(String(255), nullable=False)    # "Production API Key"
    key_hash:     Mapped[str]        = mapped_column(String(255), nullable=False, unique=True)
    key_prefix:   Mapped[str]        = mapped_column(String(20), nullable=False)     # "sk_live_AbCd" — shown in UI
    scope:        Mapped[APIKeyScope]= mapped_column(SAEnum(APIKeyScope), default=APIKeyScope.FULL)
    is_active:    Mapped[bool]       = mapped_column(Boolean, default=True)
    last_used_at: Mapped[datetime]   = mapped_column(DateTime(timezone=True), nullable=True)
    calls_total:  Mapped[int]        = mapped_column(Integer, default=0)
    calls_today:  Mapped[int]        = mapped_column(Integer, default=0)
    expires_at:   Mapped[datetime]   = mapped_column(DateTime(timezone=True), nullable=True)
    created_by:   Mapped[str]        = mapped_column(String(255), nullable=True)
    notes:        Mapped[str]        = mapped_column(Text, nullable=True)
    created_at:   Mapped[datetime]   = mapped_column(DateTime(timezone=True), server_default=func.now())


class UsageEvent(Base):
    """Tracks AI call usage per tenant for billing and rate limiting."""
    __tablename__ = "usage_events"

    id:          Mapped[str]      = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id:   Mapped[str]      = mapped_column(String, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id:     Mapped[str]      = mapped_column(String, nullable=True)
    endpoint:    Mapped[str]      = mapped_column(String(255), nullable=False)
    model:       Mapped[str]      = mapped_column(String(100), nullable=True)
    tokens_used: Mapped[int]      = mapped_column(Integer, nullable=True)
    latency_ms:  Mapped[int]      = mapped_column(Integer, nullable=True)
    via_api_key: Mapped[bool]     = mapped_column(Boolean, default=False)
    created_at:  Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
