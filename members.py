"""
SportAI Suite — Onboarding Models
OnboardingSession, OnboardingSurface, OnboardingInvite
"""

import uuid
import enum
from datetime import datetime, date
from decimal import Decimal
from sqlalchemy import String, Integer, Numeric, Boolean, DateTime, Date, Text, Enum as SAEnum, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from core.database import Base


class OnboardingStep(str, enum.Enum):
    ORGANIZATION = "organization"
    FACILITIES   = "facilities"
    STAFF        = "staff"
    MODULES      = "modules"
    BILLING      = "billing"
    COMPLETE     = "complete"


class OnboardingSession(Base):
    __tablename__ = "onboarding_sessions"

    id:                  Mapped[str]              = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id:           Mapped[str]              = mapped_column(String, unique=True, nullable=False, index=True)
    current_step:        Mapped[OnboardingStep]   = mapped_column(SAEnum(OnboardingStep), default=OnboardingStep.ORGANIZATION)
    # Step completion flags
    org_complete:        Mapped[bool]             = mapped_column(Boolean, default=False)
    facilities_complete: Mapped[bool]             = mapped_column(Boolean, default=False)
    staff_complete:      Mapped[bool]             = mapped_column(Boolean, default=False)
    modules_complete:    Mapped[bool]             = mapped_column(Boolean, default=False)
    billing_complete:    Mapped[bool]             = mapped_column(Boolean, default=False)
    completed:           Mapped[bool]             = mapped_column(Boolean, default=False)
    # Org info
    facility_name:       Mapped[str]              = mapped_column(String(200), nullable=True)
    facility_type:       Mapped[str]              = mapped_column(String(50),  nullable=True)
    address:             Mapped[str]              = mapped_column(String(300), nullable=True)
    city:                Mapped[str]              = mapped_column(String(100), nullable=True)
    state:               Mapped[str]              = mapped_column(String(50),  nullable=True)
    zip_code:            Mapped[str]              = mapped_column(String(20),  nullable=True)
    phone:               Mapped[str]              = mapped_column(String(30),  nullable=True)
    website:             Mapped[str]              = mapped_column(String(200), nullable=True)
    primary_sport:       Mapped[str]              = mapped_column(String(100), nullable=True)
    annual_visitors_est: Mapped[int]              = mapped_column(Integer, nullable=True)
    # Facilities summary
    surface_count:       Mapped[int]              = mapped_column(Integer, default=0)
    total_sqft:          Mapped[int]              = mapped_column(Integer, nullable=True)
    amenities:           Mapped[str]              = mapped_column(String(500), nullable=True)
    # Staff
    staff_invited:       Mapped[int]              = mapped_column(Integer, default=0)
    # Modules
    modules_enabled:     Mapped[str]              = mapped_column(Text, nullable=True)  # comma-separated
    # Billing
    plan_tier:           Mapped[str]              = mapped_column(String(50), nullable=True)
    tos_accepted:        Mapped[bool]             = mapped_column(Boolean, default=False)
    go_live_date:        Mapped[date]             = mapped_column(Date, nullable=True)
    completed_at:        Mapped[datetime]         = mapped_column(DateTime(timezone=True), nullable=True)
    created_at:          Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:          Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    surfaces: Mapped[list["OnboardingSurface"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    invites:  Mapped[list["OnboardingInvite"]]  = relationship(back_populates="session", cascade="all, delete-orphan")


class OnboardingSurface(Base):
    __tablename__ = "onboarding_surfaces"

    id:           Mapped[str]     = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id:   Mapped[str]     = mapped_column(String, nullable=False, index=True)
    name:         Mapped[str]     = mapped_column(String(200), nullable=False)
    surface_type: Mapped[str]     = mapped_column(String(50), nullable=False)
    dimensions:   Mapped[str]     = mapped_column(String(100), nullable=True)
    capacity:     Mapped[int]     = mapped_column(Integer, nullable=True)
    hourly_rate:  Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=True)
    prime_rate:   Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=True)
    is_indoor:    Mapped[bool]    = mapped_column(Boolean, default=True)
    created_at:   Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    from sqlalchemy.orm import relationship
    session: Mapped["OnboardingSession"] = relationship(back_populates="surfaces",
        primaryjoin="OnboardingSurface.session_id == OnboardingSession.id",
        foreign_keys=[session_id])


class OnboardingInvite(Base):
    __tablename__ = "onboarding_invites"

    id:           Mapped[str]      = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id:   Mapped[str]      = mapped_column(String, nullable=False, index=True)
    email:        Mapped[str]      = mapped_column(String(200), nullable=False)
    first_name:   Mapped[str]      = mapped_column(String(100), nullable=False)
    last_name:    Mapped[str]      = mapped_column(String(100), nullable=False)
    role:         Mapped[str]      = mapped_column(String(30), nullable=False)
    invite_token: Mapped[str]      = mapped_column(String(80), unique=True, nullable=False)
    accepted:     Mapped[bool]     = mapped_column(Boolean, default=False)
    accepted_at:  Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at:   Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at:   Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    from sqlalchemy.orm import relationship
    session: Mapped["OnboardingSession"] = relationship(back_populates="invites",
        primaryjoin="OnboardingInvite.session_id == OnboardingSession.id",
        foreign_keys=[session_id])
