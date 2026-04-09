"""
NXS SportAI — Revenue AI Models
RevenueSnapshot, RevenueOptimizationLog, PricingAlert
"""

import uuid
import enum
from datetime import datetime, date
from decimal import Decimal
from sqlalchemy import String, Integer, Numeric, Boolean, DateTime, Date, Text, Enum as SAEnum, func
from sqlalchemy.orm import Mapped, mapped_column
from core.database import Base


class AlertSeverity(str, enum.Enum):
    INFO    = "info"
    WARNING = "warning"
    URGENT  = "urgent"


class AlertType(str, enum.Enum):
    RESCUE_PRICING    = "rescue_pricing"
    UTILIZATION_LOW   = "utilization_low"
    REVENUE_BEHIND    = "revenue_behind"
    CHURN_RISK        = "churn_risk"
    OPPORTUNITY       = "opportunity"
    NO_SHOW_SPIKE     = "no_show_spike"


class RevenueSnapshot(Base):
    __tablename__ = "revenue_snapshots"

    id:               Mapped[str]     = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    snapshot_date:    Mapped[date]    = mapped_column(Date, nullable=False, index=True)
    booking_mtd:      Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    booking_ytd:      Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    membership_mrr:   Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    tournament_ytd:   Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    sponsorship_ytd:  Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    foundation_ytd:   Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    replay_ytd:       Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    grant_ytd:        Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    total_ytd:        Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    annual_target:    Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    ai_uplift_est:    Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    notes:            Mapped[str]     = mapped_column(Text, nullable=True)
    created_at:       Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RevenueOptimizationLog(Base):
    __tablename__ = "revenue_optimization_log"

    id:               Mapped[str]     = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    module:           Mapped[str]     = mapped_column(String(50), nullable=False, index=True)
    action_type:      Mapped[str]     = mapped_column(String(50), nullable=False)
    resource_id:      Mapped[str]     = mapped_column(String(50), nullable=True)
    slot_label:       Mapped[str]     = mapped_column(String(200), nullable=True)
    original_price:   Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=True)
    optimized_price:  Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=True)
    revenue_impact:   Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=True)
    ai_recommendation: Mapped[str]   = mapped_column(Text, nullable=True)
    applied:          Mapped[bool]    = mapped_column(Boolean, default=False)
    applied_at:       Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at:       Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PricingAlert(Base):
    __tablename__ = "pricing_alerts"

    id:           Mapped[str]           = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    alert_type:   Mapped[AlertType]     = mapped_column(SAEnum(AlertType), nullable=False, index=True)
    severity:     Mapped[AlertSeverity] = mapped_column(SAEnum(AlertSeverity), default=AlertSeverity.WARNING)
    title:        Mapped[str]           = mapped_column(String(200), nullable=False)
    detail:       Mapped[str]           = mapped_column(Text, nullable=True)
    resource_id:  Mapped[str]           = mapped_column(String(50), nullable=True)
    resolved:     Mapped[bool]          = mapped_column(Boolean, default=False)
    resolved_at:  Mapped[datetime]      = mapped_column(DateTime(timezone=True), nullable=True)
    created_at:   Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now())


# Re-export for cross-module use (waitlist no-show)
from models.domain import NoShowRecord  # noqa: F401, E402
