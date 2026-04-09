"""
Domain models — Booking, Member, Event, Sponsor, Facility, Staff.
These replace the CSV files (bookings.csv, members.csv, etc.)
while maintaining full backward compatibility with existing AI modules
via the services/csv_bridge.py compatibility layer.
"""

import uuid
import enum
from datetime import datetime, date, time
from decimal import Decimal
from sqlalchemy import (
    String, Integer, Numeric, Boolean, DateTime, Date, Time,
    Text, ForeignKey, Enum as SAEnum, func, JSON
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from core.database import Base


# ── Facility ──────────────────────────────────────────────────────────────────

class FacilityType(str, enum.Enum):
    LARGE_DOME   = "large_dome"      # 294'x584', 171,700 sqft turf
    SMALLER_DOME = "smaller_dome"    # 36,100 sqft hardcourt
    HEALTH_CENTER = "health_center"  # 15,700 sqft
    OUTDOOR_SOCCER = "outdoor_soccer"  # 195'x330' fields
    HOCKEY_RINK  = "hockey_rink"
    CAMPGROUND   = "campground"


class Facility(Base):
    __tablename__ = "facilities"

    id:          Mapped[str]         = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name:        Mapped[str]         = mapped_column(String(255), nullable=False)
    type:        Mapped[FacilityType] = mapped_column(SAEnum(FacilityType), nullable=False)
    sqft:        Mapped[int]         = mapped_column(Integer, nullable=True)
    capacity:    Mapped[int]         = mapped_column(Integer, nullable=True)
    is_active:   Mapped[bool]        = mapped_column(Boolean, default=True)
    metadata_:   Mapped[dict]        = mapped_column("metadata", JSON, default=dict)
    # ISG April 2026 specs embedded per facility
    ffe_elevation: Mapped[int]       = mapped_column(Integer, nullable=True)  # FFE in feet
    dimensions:  Mapped[str]         = mapped_column(String(100), nullable=True)

    bookings: Mapped[list["Booking"]] = relationship(back_populates="facility")


# ── Member ────────────────────────────────────────────────────────────────────

class MembershipTier(str, enum.Enum):
    YOUTH_SENIOR      = "youth_senior"      # $49/mo
    COMMUNITY         = "community"          # $79/mo
    PREMIER           = "premier"            # $149/mo
    CHAMPIONSHIP      = "championship"       # $199/mo
    ELITE_PERFORMANCE = "elite_performance"  # $299/mo


MEMBERSHIP_RATES = {
    MembershipTier.YOUTH_SENIOR:      49,
    MembershipTier.COMMUNITY:         79,
    MembershipTier.PREMIER:          149,
    MembershipTier.CHAMPIONSHIP:     199,
    MembershipTier.ELITE_PERFORMANCE: 299,
}


class Member(Base):
    __tablename__ = "members"

    id:               Mapped[str]            = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id:          Mapped[str]            = mapped_column(String, ForeignKey("users.id"), nullable=False)
    first_name:       Mapped[str]            = mapped_column(String(100), nullable=False)
    last_name:        Mapped[str]            = mapped_column(String(100), nullable=False)
    email:            Mapped[str]            = mapped_column(String(255), nullable=False)
    phone:            Mapped[str]            = mapped_column(String(20), nullable=True)
    tier:             Mapped[MembershipTier] = mapped_column(SAEnum(MembershipTier), default=MembershipTier.COMMUNITY)
    join_date:        Mapped[date]           = mapped_column(Date, nullable=False)
    last_visit:       Mapped[datetime]       = mapped_column(DateTime(timezone=True), nullable=True)
    is_active:        Mapped[bool]           = mapped_column(Boolean, default=True)
    churn_score:      Mapped[float]          = mapped_column(Numeric(4, 3), nullable=True)  # 0.0–1.0, from AI
    lifetime_value:   Mapped[Decimal]        = mapped_column(Numeric(10, 2), default=0)
    health_consent:   Mapped[bool]           = mapped_column(Boolean, default=False)  # HSA/FSA eligibility
    created_at:       Mapped[datetime]       = mapped_column(DateTime(timezone=True), server_default=func.now())

    bookings: Mapped[list["Booking"]] = relationship(back_populates="member")


# ── Booking ───────────────────────────────────────────────────────────────────

class BookingStatus(str, enum.Enum):
    PENDING   = "pending"
    CONFIRMED = "confirmed"
    WAITLIST  = "waitlist"
    CANCELLED = "cancelled"
    NO_SHOW   = "no_show"
    COMPLETED = "completed"


class Booking(Base):
    __tablename__ = "bookings"

    id:            Mapped[str]           = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    member_id:     Mapped[str]           = mapped_column(String, ForeignKey("members.id"), nullable=False)
    facility_id:   Mapped[str]           = mapped_column(String, ForeignKey("facilities.id"), nullable=False)
    sport_type:    Mapped[str]           = mapped_column(String(100), nullable=False)
    booking_date:  Mapped[date]          = mapped_column(Date, nullable=False)
    start_time:    Mapped[time]          = mapped_column(Time, nullable=False)
    duration_mins: Mapped[int]           = mapped_column(Integer, nullable=False)
    status:        Mapped[BookingStatus] = mapped_column(SAEnum(BookingStatus), default=BookingStatus.PENDING)
    # Dynamic pricing — from pricing engine
    base_rate:     Mapped[Decimal]       = mapped_column(Numeric(8, 2), nullable=False)
    final_price:   Mapped[Decimal]       = mapped_column(Numeric(8, 2), nullable=False)
    demand_score:  Mapped[float]         = mapped_column(Numeric(4, 3), nullable=True)
    stripe_payment_id: Mapped[str]       = mapped_column(String(255), nullable=True)
    waitlist_position: Mapped[int]       = mapped_column(Integer, nullable=True)
    created_at:    Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now())

    member:   Mapped["Member"]   = relationship(back_populates="bookings")
    facility: Mapped["Facility"] = relationship(back_populates="bookings")


# ── Event ─────────────────────────────────────────────────────────────────────

class EventCategory(str, enum.Enum):
    NATIONAL_CHAMPIONSHIP = "national_championship"
    REGIONAL_TOURNAMENT   = "regional_tournament"
    LOCAL_LEAGUE          = "local_league"
    CORPORATE_EVENT       = "corporate_event"
    CAMP                  = "camp"
    CLINIC                = "clinic"
    COMMUNITY             = "community"


class Event(Base):
    __tablename__ = "events"

    id:                  Mapped[str]           = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name:                Mapped[str]           = mapped_column(String(255), nullable=False)
    category:            Mapped[EventCategory] = mapped_column(SAEnum(EventCategory), nullable=False)
    sport:               Mapped[str]           = mapped_column(String(100), nullable=False)
    facility_id:         Mapped[str]           = mapped_column(String, ForeignKey("facilities.id"), nullable=True)
    start_date:          Mapped[date]          = mapped_column(Date, nullable=False)
    end_date:            Mapped[date]          = mapped_column(Date, nullable=False)
    expected_attendance: Mapped[int]           = mapped_column(Integer, nullable=True)
    actual_attendance:   Mapped[int]           = mapped_column(Integer, nullable=True)
    organizer:           Mapped[str]           = mapped_column(String(255), nullable=True)
    revenue:             Mapped[Decimal]       = mapped_column(Numeric(12, 2), default=0)
    status:              Mapped[str]           = mapped_column(String(50), default="upcoming")
    notes:               Mapped[str]           = mapped_column(Text, nullable=True)
    created_at:          Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now())


# ── Sponsor ───────────────────────────────────────────────────────────────────

class SponsorTier(str, enum.Enum):
    TITLE           = "title"           # $2,000,000/yr — naming rights
    FOUNDING        = "founding"        # $500,000/yr
    PREMIUM         = "premium"         # $250,000/yr
    CHAMPION        = "champion"        # $100,000/yr
    ASSOCIATE       = "associate"       # $50,000/yr
    COMMUNITY       = "community"       # $20,000/yr


SPONSOR_RATES = {
    SponsorTier.TITLE:     2000000,
    SponsorTier.FOUNDING:   500000,
    SponsorTier.PREMIUM:    250000,
    SponsorTier.CHAMPION:   100000,
    SponsorTier.ASSOCIATE:   50000,
    SponsorTier.COMMUNITY:   20000,
}


class Sponsor(Base):
    __tablename__ = "sponsors"

    id:               Mapped[str]        = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    company_name:     Mapped[str]        = mapped_column(String(255), nullable=False)
    contact_name:     Mapped[str]        = mapped_column(String(255), nullable=True)
    contact_email:    Mapped[str]        = mapped_column(String(255), nullable=True)
    tier:             Mapped[SponsorTier] = mapped_column(SAEnum(SponsorTier), nullable=False)
    sector:           Mapped[str]        = mapped_column(String(100), nullable=True)
    annual_spend:     Mapped[Decimal]    = mapped_column(Numeric(12, 2), nullable=False)
    contract_start:   Mapped[date]       = mapped_column(Date, nullable=False)
    contract_end:     Mapped[date]       = mapped_column(Date, nullable=False)
    engagement_score: Mapped[float]      = mapped_column(Numeric(4, 3), nullable=True)  # 0–1, AI-computed
    renewal_risk:     Mapped[float]      = mapped_column(Numeric(4, 3), nullable=True)  # 0–1, AI-computed
    naming_rights:    Mapped[str]        = mapped_column(String(255), nullable=True)
    is_active:        Mapped[bool]       = mapped_column(Boolean, default=True)
    created_at:       Mapped[datetime]   = mapped_column(DateTime(timezone=True), server_default=func.now())


# ── Revenue ───────────────────────────────────────────────────────────────────

class RevenueCategory(str, enum.Enum):
    MEMBERSHIP    = "membership"
    TOURNAMENT    = "tournament"
    SPONSORSHIP   = "sponsorship"
    RENTAL        = "rental"
    SPORTAI_LICENSE = "sportai_license"
    ELITE_TRAINING = "elite_training"
    FOOD_BEVERAGE = "food_beverage"
    RETAIL        = "retail"
    HEALTH_WELLNESS = "health_wellness"
    YOUTH_CAMPS   = "youth_camps"
    HOTEL         = "hotel"
    PARKING       = "parking"
    GRANT         = "grant"
    DONATION      = "donation"


class RevenueRecord(Base):
    __tablename__ = "revenue"

    id:          Mapped[str]             = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    date:        Mapped[date]            = mapped_column(Date, nullable=False, index=True)
    category:    Mapped[RevenueCategory] = mapped_column(SAEnum(RevenueCategory), nullable=False)
    amount:      Mapped[Decimal]         = mapped_column(Numeric(12, 2), nullable=False)
    source:      Mapped[str]             = mapped_column(String(255), nullable=True)
    entity:      Mapped[str]             = mapped_column(String(50), default="NXS Development LLC")
    notes:       Mapped[str]             = mapped_column(Text, nullable=True)
    created_at:  Mapped[datetime]        = mapped_column(DateTime(timezone=True), server_default=func.now())


# ── Grant ─────────────────────────────────────────────────────────────────────

class GrantStatus(str, enum.Enum):
    IDENTIFIED  = "identified"
    DRAFTING    = "drafting"
    SUBMITTED   = "submitted"
    UNDER_REVIEW = "under_review"
    AWARDED     = "awarded"
    DECLINED    = "declined"
    RENEWED     = "renewed"


class Grant(Base):
    __tablename__ = "grants"

    id:             Mapped[str]         = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name:           Mapped[str]         = mapped_column(String(255), nullable=False)
    funder:         Mapped[str]         = mapped_column(String(255), nullable=False)
    # Foundation-only grants require 501(c)(3)
    requires_nonprofit: Mapped[bool]    = mapped_column(Boolean, default=True)
    amount_requested: Mapped[Decimal]   = mapped_column(Numeric(12, 2), nullable=True)
    amount_awarded:   Mapped[Decimal]   = mapped_column(Numeric(12, 2), nullable=True)
    deadline:         Mapped[date]      = mapped_column(Date, nullable=True)
    status:           Mapped[GrantStatus] = mapped_column(SAEnum(GrantStatus), default=GrantStatus.IDENTIFIED)
    ai_match_score:   Mapped[float]     = mapped_column(Numeric(4, 3), nullable=True)
    notes:            Mapped[str]       = mapped_column(Text, nullable=True)
    created_at:       Mapped[datetime]  = mapped_column(DateTime(timezone=True), server_default=func.now())


# ── Tournament ────────────────────────────────────────────────────────────────

class TournamentFormat(str, enum.Enum):
    SINGLE_ELIMINATION = "single_elimination"
    DOUBLE_ELIMINATION = "double_elimination"
    ROUND_ROBIN        = "round_robin"
    POOL_PLAY_BRACKET  = "pool_play_bracket"   # pool stage → elimination bracket
    POOL_PLAY_ONLY     = "pool_play_only"


class TournamentStatus(str, enum.Enum):
    DRAFT             = "draft"
    REGISTRATION_OPEN = "registration_open"
    SCHEDULED         = "scheduled"
    IN_PROGRESS       = "in_progress"
    COMPLETED         = "completed"
    CANCELLED         = "cancelled"


class Tournament(Base):
    __tablename__ = "tournaments"

    id:                 Mapped[str]               = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name:               Mapped[str]               = mapped_column(String(255), nullable=False)
    sport:              Mapped[str]               = mapped_column(String(100), nullable=False)
    format:             Mapped[TournamentFormat]  = mapped_column(SAEnum(TournamentFormat), nullable=False)
    status:             Mapped[TournamentStatus]  = mapped_column(SAEnum(TournamentStatus), default=TournamentStatus.DRAFT)
    facility_id:        Mapped[str]               = mapped_column(String, ForeignKey("facilities.id"), nullable=True)
    start_date:         Mapped[date]              = mapped_column(Date, nullable=False)
    end_date:           Mapped[date]              = mapped_column(Date, nullable=False)
    # Capacity & structure
    max_teams:          Mapped[int]               = mapped_column(Integer, nullable=False, default=16)
    pool_count:         Mapped[int]               = mapped_column(Integer, nullable=True)   # for pool play
    courts_available:   Mapped[int]               = mapped_column(Integer, nullable=False, default=4)
    game_duration_mins: Mapped[int]               = mapped_column(Integer, nullable=False, default=60)
    break_mins:         Mapped[int]               = mapped_column(Integer, nullable=False, default=15)
    start_hour:         Mapped[int]               = mapped_column(Integer, nullable=False, default=8)
    end_hour:           Mapped[int]               = mapped_column(Integer, nullable=False, default=20)
    # Revenue
    entry_fee:          Mapped[Decimal]           = mapped_column(Numeric(8, 2), nullable=False, default=Decimal("0"))
    revenue_projected:  Mapped[Decimal]           = mapped_column(Numeric(12, 2), nullable=True)
    revenue_actual:     Mapped[Decimal]           = mapped_column(Numeric(12, 2), nullable=True)
    # AI output
    ai_schedule:        Mapped[dict]              = mapped_column("ai_schedule", JSON, default=dict)
    ai_optimization_notes: Mapped[str]            = mapped_column(Text, nullable=True)
    ai_generated_at:    Mapped[datetime]          = mapped_column(DateTime(timezone=True), nullable=True)
    # Meta
    organizer_name:     Mapped[str]               = mapped_column(String(255), nullable=True)
    organizer_email:    Mapped[str]               = mapped_column(String(255), nullable=True)
    notes:              Mapped[str]               = mapped_column(Text, nullable=True)
    created_at:         Mapped[datetime]          = mapped_column(DateTime(timezone=True), server_default=func.now())

    teams: Mapped[list["TournamentTeam"]] = relationship(back_populates="tournament", cascade="all, delete-orphan")
    games: Mapped[list["TournamentGame"]] = relationship(back_populates="tournament", cascade="all, delete-orphan")


class TournamentTeam(Base):
    __tablename__ = "tournament_teams"

    id:             Mapped[str]  = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tournament_id:  Mapped[str]  = mapped_column(String, ForeignKey("tournaments.id"), nullable=False)
    name:           Mapped[str]  = mapped_column(String(255), nullable=False)
    contact_name:   Mapped[str]  = mapped_column(String(255), nullable=True)
    contact_email:  Mapped[str]  = mapped_column(String(255), nullable=True)
    pool_number:    Mapped[int]  = mapped_column(Integer, nullable=True)   # null = unassigned
    seed:           Mapped[int]  = mapped_column(Integer, nullable=True)
    # Live standings
    wins:           Mapped[int]  = mapped_column(Integer, default=0)
    losses:         Mapped[int]  = mapped_column(Integer, default=0)
    ties:           Mapped[int]  = mapped_column(Integer, default=0)
    points_for:     Mapped[int]  = mapped_column(Integer, default=0)
    points_against: Mapped[int]  = mapped_column(Integer, default=0)
    eliminated:     Mapped[bool] = mapped_column(Boolean, default=False)
    created_at:     Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    tournament: Mapped["Tournament"] = relationship(back_populates="teams")


class GameStatus(str, enum.Enum):
    SCHEDULED   = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED   = "completed"
    CANCELLED   = "cancelled"
    BYE         = "bye"


class TournamentGame(Base):
    __tablename__ = "tournament_games"

    id:             Mapped[str]        = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tournament_id:  Mapped[str]        = mapped_column(String, ForeignKey("tournaments.id"), nullable=False)
    round_name:     Mapped[str]        = mapped_column(String(100), nullable=False)  # "Pool A Game 1", "Semifinal 2"
    round_number:   Mapped[int]        = mapped_column(Integer, nullable=False)
    game_number:    Mapped[int]        = mapped_column(Integer, nullable=False)
    bracket_position: Mapped[str]      = mapped_column(String(50), nullable=True)    # "W1", "L2", etc.
    court_number:   Mapped[int]        = mapped_column(Integer, nullable=False)
    team_a_id:      Mapped[str]        = mapped_column(String, ForeignKey("tournament_teams.id"), nullable=True)
    team_b_id:      Mapped[str]        = mapped_column(String, ForeignKey("tournament_teams.id"), nullable=True)
    scheduled_start: Mapped[datetime]  = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_end:  Mapped[datetime]   = mapped_column(DateTime(timezone=True), nullable=False)
    score_a:        Mapped[int]        = mapped_column(Integer, nullable=True)
    score_b:        Mapped[int]        = mapped_column(Integer, nullable=True)
    winner_id:      Mapped[str]        = mapped_column(String, nullable=True)
    status:         Mapped[GameStatus] = mapped_column(SAEnum(GameStatus), default=GameStatus.SCHEDULED)
    notes:          Mapped[str]        = mapped_column(Text, nullable=True)

    tournament: Mapped["Tournament"] = relationship(back_populates="games")


# ── Board of Directors & Committees ──────────────────────────────────────────

class DirectorRole(str, enum.Enum):
    CHAIR              = "chair"
    VICE_CHAIR         = "vice_chair"
    SECRETARY          = "secretary"
    TREASURER          = "treasurer"
    DIRECTOR           = "director"
    ADVISORY           = "advisory"
    EXECUTIVE_DIRECTOR = "executive_director"


class EntityType(str, enum.Enum):
    DEVELOPMENT = "NXS Development LLC"
    FOUNDATION  = "NXS Foundation Inc."
    BOTH        = "Both Entities"


class Director(Base):
    __tablename__ = "directors"

    id:             Mapped[str]          = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name:           Mapped[str]          = mapped_column(String(255), nullable=False)
    role:           Mapped[DirectorRole] = mapped_column(SAEnum(DirectorRole), nullable=False)
    entity:         Mapped[EntityType]   = mapped_column(SAEnum(EntityType), default=EntityType.BOTH)
    email:          Mapped[str]          = mapped_column(String(255), nullable=True)
    phone:          Mapped[str]          = mapped_column(String(30), nullable=True)
    bio:            Mapped[str]          = mapped_column(Text, nullable=True)
    expertise:      Mapped[str]          = mapped_column(String(500), nullable=True)  # comma-separated
    term_start:     Mapped[date]         = mapped_column(Date, nullable=True)
    term_end:       Mapped[date]         = mapped_column(Date, nullable=True)
    is_active:      Mapped[bool]         = mapped_column(Boolean, default=True)
    created_at:     Mapped[datetime]     = mapped_column(DateTime(timezone=True), server_default=func.now())

    committee_memberships: Mapped[list["CommitteeMembership"]] = relationship(back_populates="director", cascade="all, delete-orphan")


class CommitteeType(str, enum.Enum):
    # LPF Board Governance Structure — 7 Standing Committees
    EXECUTIVE              = "executive"             # Monthly · Chair
    FINANCE_AUDIT          = "finance_audit"         # Monthly · Treasurer
    DEVELOPMENT_FUNDRAISING= "development_fundraising" # Monthly · Development Chair
    PROGRAMS_IMPACT        = "programs_impact"       # Bi-monthly · Program Chair
    GOVERNANCE_NOMINATIONS = "governance_nominations"# Quarterly · Board Chair
    MARKETING_COMMUNICATIONS= "marketing_communications" # Bi-monthly · Corporate Rep
    FACILITIES_OPERATIONS  = "facilities_operations" # Quarterly · Technology Leader
    AD_HOC                 = "ad_hoc"               # Special purpose


class Committee(Base):
    __tablename__ = "committees"

    id:          Mapped[str]           = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name:        Mapped[str]           = mapped_column(String(255), nullable=False)
    type:        Mapped[CommitteeType] = mapped_column(SAEnum(CommitteeType), nullable=False)
    entity:      Mapped[EntityType]    = mapped_column(SAEnum(EntityType), default=EntityType.BOTH)
    charter:     Mapped[str]           = mapped_column(Text, nullable=True)
    is_active:   Mapped[bool]          = mapped_column(Boolean, default=True)
    created_at:  Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now())

    memberships: Mapped[list["CommitteeMembership"]] = relationship(back_populates="committee", cascade="all, delete-orphan")


class CommitteeMembership(Base):
    __tablename__ = "committee_memberships"

    id:           Mapped[str]  = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    director_id:  Mapped[str]  = mapped_column(String, ForeignKey("directors.id"), nullable=False)
    committee_id: Mapped[str]  = mapped_column(String, ForeignKey("committees.id"), nullable=False)
    is_chair:     Mapped[bool] = mapped_column(Boolean, default=False)
    joined_at:    Mapped[date] = mapped_column(Date, nullable=True)

    director:   Mapped["Director"]   = relationship(back_populates="committee_memberships")
    committee:  Mapped["Committee"]  = relationship(back_populates="memberships")


class MeetingType(str, enum.Enum):
    REGULAR     = "regular"
    SPECIAL     = "special"
    ANNUAL      = "annual"
    EMERGENCY   = "emergency"
    COMMITTEE   = "committee"


class MeetingStatus(str, enum.Enum):
    SCHEDULED   = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED   = "completed"
    CANCELLED   = "cancelled"


class BoardMeeting(Base):
    __tablename__ = "board_meetings"

    id:               Mapped[str]           = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title:            Mapped[str]           = mapped_column(String(255), nullable=False)
    entity:           Mapped[EntityType]    = mapped_column(SAEnum(EntityType), nullable=False)
    committee_id:     Mapped[str]           = mapped_column(String, ForeignKey("committees.id"), nullable=True)
    meeting_type:     Mapped[MeetingType]   = mapped_column(SAEnum(MeetingType), default=MeetingType.REGULAR)
    status:           Mapped[MeetingStatus] = mapped_column(SAEnum(MeetingStatus), default=MeetingStatus.SCHEDULED)
    scheduled_date:   Mapped[datetime]      = mapped_column(DateTime(timezone=True), nullable=False)
    location:         Mapped[str]           = mapped_column(String(255), nullable=True)
    quorum_met:       Mapped[bool]          = mapped_column(Boolean, nullable=True)
    attendees_count:  Mapped[int]           = mapped_column(Integer, nullable=True)
    ai_agenda:        Mapped[dict]          = mapped_column("ai_agenda", JSON, default=dict)
    ai_minutes:       Mapped[str]           = mapped_column(Text, nullable=True)
    ai_briefing:      Mapped[dict]          = mapped_column("ai_briefing", JSON, default=dict)
    notes:            Mapped[str]           = mapped_column(Text, nullable=True)
    created_at:       Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now())

    resolutions: Mapped[list["Resolution"]] = relationship(back_populates="meeting", cascade="all, delete-orphan")


class ResolutionStatus(str, enum.Enum):
    DRAFT     = "draft"
    PROPOSED  = "proposed"
    PASSED    = "passed"
    FAILED    = "failed"
    TABLED    = "tabled"
    WITHDRAWN = "withdrawn"


class Resolution(Base):
    __tablename__ = "resolutions"

    id:             Mapped[str]              = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    meeting_id:     Mapped[str]              = mapped_column(String, ForeignKey("board_meetings.id"), nullable=True)
    resolution_no:  Mapped[str]              = mapped_column(String(50), nullable=False)   # e.g. "2026-001"
    title:          Mapped[str]              = mapped_column(String(255), nullable=False)
    body:           Mapped[str]              = mapped_column(Text, nullable=False)
    status:         Mapped[ResolutionStatus] = mapped_column(SAEnum(ResolutionStatus), default=ResolutionStatus.DRAFT)
    votes_for:      Mapped[int]              = mapped_column(Integer, nullable=True)
    votes_against:  Mapped[int]              = mapped_column(Integer, nullable=True)
    votes_abstain:  Mapped[int]              = mapped_column(Integer, nullable=True)
    effective_date: Mapped[date]             = mapped_column(Date, nullable=True)
    notes:          Mapped[str]              = mapped_column(Text, nullable=True)
    created_at:     Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now())

    meeting: Mapped[Optional["BoardMeeting"]] = relationship(back_populates="resolutions")


# ── Court / Turf Surfaces ─────────────────────────────────────────────────────

class SurfaceType(str, enum.Enum):
    ARTIFICIAL_TURF  = "artificial_turf"    # Large dome — 294'×584' full turf
    HARDCOURT        = "hardcourt"           # Smaller dome — basketball/volleyball
    OUTDOOR_GRASS    = "outdoor_grass"       # Outdoor soccer fields
    OUTDOOR_TURF     = "outdoor_turf"        # Outdoor artificial turf
    ICE              = "ice"                 # Hockey rink
    CUSHION_COURT    = "cushion_court"       # Pickleball / tennis
    MULTI_SPORT      = "multi_sport"


class SurfaceStatus(str, enum.Enum):
    OPEN        = "open"
    MAINTENANCE = "maintenance"
    RESERVED    = "reserved"       # private event block
    CLOSED      = "closed"         # permanent / season close
    WEATHER_HOLD = "weather_hold"  # outdoor weather suspension


class CourtSurface(Base):
    """
    Named sub-unit of a facility. A facility may contain multiple courts/fields.
    e.g. Large Dome → Field 1 (full), Field 1A (half-north), Field 1B (half-south)
         Smaller Dome → Court 1 … Court 6 (basketball), Court 7-10 (volleyball)
    """
    __tablename__ = "court_surfaces"

    id:              Mapped[str]           = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    facility_id:     Mapped[str]           = mapped_column(String, ForeignKey("facilities.id"), nullable=False)
    name:            Mapped[str]           = mapped_column(String(100), nullable=False)   # "Court 3", "Field A North"
    display_order:   Mapped[int]           = mapped_column(Integer, default=0)
    surface_type:    Mapped[SurfaceType]   = mapped_column(SAEnum(SurfaceType), nullable=False)
    status:          Mapped[SurfaceStatus] = mapped_column(SAEnum(SurfaceStatus), default=SurfaceStatus.OPEN)
    sqft:            Mapped[int]           = mapped_column(Integer, nullable=True)
    dimensions:      Mapped[str]           = mapped_column(String(100), nullable=True)    # "84'×50'"
    # Sport compatibility — comma-separated, e.g. "soccer,lacrosse,football"
    compatible_sports: Mapped[str]         = mapped_column(String(500), nullable=True)
    # Concurrent capacity — how many bookings can share this surface
    concurrent_capacity: Mapped[int]       = mapped_column(Integer, default=1)
    # Pricing override (null = inherit facility base rate)
    hourly_rate_override: Mapped[Decimal]  = mapped_column(Numeric(8, 2), nullable=True)
    # Maintenance
    last_maintenance: Mapped[date]         = mapped_column(Date, nullable=True)
    maintenance_interval_days: Mapped[int] = mapped_column(Integer, default=30)
    notes:           Mapped[str]           = mapped_column(Text, nullable=True)
    is_active:       Mapped[bool]          = mapped_column(Boolean, default=True)
    created_at:      Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now())

    blocks: Mapped[list["SurfaceBlock"]] = relationship(back_populates="surface", cascade="all, delete-orphan")


class BlockType(str, enum.Enum):
    MAINTENANCE  = "maintenance"
    PRIVATE_RENT = "private_rent"
    TOURNAMENT   = "tournament"
    LEAGUE       = "league"
    CAMP         = "camp"
    WEATHER      = "weather"
    OTHER        = "other"


class SurfaceBlock(Base):
    """
    Scheduled block on a court/field (maintenance, private event, league hold, etc.).
    Blocks prevent public booking during the window.
    """
    __tablename__ = "surface_blocks"

    id:           Mapped[str]       = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    surface_id:   Mapped[str]       = mapped_column(String, ForeignKey("court_surfaces.id"), nullable=False)
    block_type:   Mapped[BlockType] = mapped_column(SAEnum(BlockType), nullable=False)
    title:        Mapped[str]       = mapped_column(String(255), nullable=False)
    start_dt:     Mapped[datetime]  = mapped_column(DateTime(timezone=True), nullable=False)
    end_dt:       Mapped[datetime]  = mapped_column(DateTime(timezone=True), nullable=False)
    # Revenue for private rent blocks
    block_revenue: Mapped[Decimal]  = mapped_column(Numeric(10, 2), nullable=True)
    notes:        Mapped[str]       = mapped_column(Text, nullable=True)
    created_by:   Mapped[str]       = mapped_column(String(255), nullable=True)
    created_at:   Mapped[datetime]  = mapped_column(DateTime(timezone=True), server_default=func.now())

    surface: Mapped["CourtSurface"] = relationship(back_populates="blocks")


# ── Level Playing Field Foundation ────────────────────────────────────────────
#
# NXS Foundation Inc. (501c3) — charitable arm of NXS National Complex.
# Mission: ensure every youth in the region has access to sport regardless of
# economic circumstance. Programs include scholarships, free community access
# blocks, subsidized camps/clinics, and community health initiatives.

class ScholarshipStatus(str, enum.Enum):
    APPLIED      = "applied"
    UNDER_REVIEW = "under_review"
    APPROVED     = "approved"
    AWARDED      = "awarded"
    DECLINED     = "declined"
    WAITLISTED   = "waitlisted"
    EXPIRED      = "expired"

class ScholarshipType(str, enum.Enum):
    FULL_MEMBERSHIP   = "full_membership"    # 100% membership fee coverage
    PARTIAL_MEMBERSHIP= "partial_membership" # Sliding scale
    CAMP_CLINIC       = "camp_clinic"        # Single program access
    LEAGUE_SEASON     = "league_season"      # Full league registration
    TRAINING          = "training"           # Elite/specialized training
    EQUIPMENT         = "equipment"          # Gear + apparel
    TRANSPORTATION    = "transportation"     # Ride-share / bus pass supplement
    MULTI_YEAR        = "multi_year"         # 2–3 year commitment awards

class ScholarshipApplication(Base):
    __tablename__ = "scholarship_applications"

    id:               Mapped[str]               = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    applicant_name:   Mapped[str]               = mapped_column(String(255), nullable=False)
    applicant_age:    Mapped[int]               = mapped_column(Integer, nullable=True)
    guardian_name:    Mapped[str]               = mapped_column(String(255), nullable=True)
    guardian_email:   Mapped[str]               = mapped_column(String(255), nullable=True)
    guardian_phone:   Mapped[str]               = mapped_column(String(30),  nullable=True)
    school:           Mapped[str]               = mapped_column(String(255), nullable=True)
    grade:            Mapped[str]               = mapped_column(String(20),  nullable=True)
    sport:            Mapped[str]               = mapped_column(String(100), nullable=False)
    scholarship_type: Mapped[ScholarshipType]   = mapped_column(SAEnum(ScholarshipType), nullable=False)
    amount_requested: Mapped[Decimal]           = mapped_column(Numeric(8, 2), nullable=True)
    household_size:   Mapped[int]               = mapped_column(Integer, nullable=True)
    annual_income:    Mapped[int]               = mapped_column(Integer, nullable=True)   # household income band
    free_lunch:       Mapped[bool]              = mapped_column(Boolean, nullable=True)    # NSLP qualifier proxy
    essay:            Mapped[str]               = mapped_column(Text, nullable=True)
    status:           Mapped[ScholarshipStatus] = mapped_column(SAEnum(ScholarshipStatus), default=ScholarshipStatus.APPLIED)
    ai_score:         Mapped[float]             = mapped_column(Numeric(4, 3), nullable=True)  # 0–1 need/fit score
    ai_notes:         Mapped[str]               = mapped_column(Text, nullable=True)
    reviewer_notes:   Mapped[str]               = mapped_column(Text, nullable=True)
    applied_at:       Mapped[datetime]          = mapped_column(DateTime(timezone=True), server_default=func.now())
    reviewed_at:      Mapped[datetime]          = mapped_column(DateTime(timezone=True), nullable=True)

    award: Mapped[Optional["ScholarshipAward"]] = relationship(back_populates="application", uselist=False)


class ScholarshipAward(Base):
    __tablename__ = "scholarship_awards"

    id:               Mapped[str]          = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    application_id:   Mapped[str]          = mapped_column(String, ForeignKey("scholarship_applications.id"), nullable=False, unique=True)
    amount_awarded:   Mapped[Decimal]      = mapped_column(Numeric(8, 2), nullable=False)
    scholarship_type: Mapped[ScholarshipType] = mapped_column(SAEnum(ScholarshipType), nullable=False)
    sport:            Mapped[str]          = mapped_column(String(100), nullable=False)
    award_date:       Mapped[date]         = mapped_column(Date, nullable=False)
    valid_through:    Mapped[date]         = mapped_column(Date, nullable=False)
    funding_source:   Mapped[str]          = mapped_column(String(255), nullable=True)   # grant, donor, operating
    is_active:        Mapped[bool]         = mapped_column(Boolean, default=True)
    renewal_count:    Mapped[int]          = mapped_column(Integer, default=0)
    notes:            Mapped[str]          = mapped_column(Text, nullable=True)
    created_at:       Mapped[datetime]     = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped["ScholarshipApplication"] = relationship(back_populates="award")


class ProgramCategory(str, enum.Enum):
    YOUTH_LEAGUE      = "youth_league"
    FREE_PLAY         = "free_play"          # Open gym / open field
    COMMUNITY_CLINIC  = "community_clinic"
    ADAPTIVE_SPORTS   = "adaptive_sports"
    SENIOR_WELLNESS   = "senior_wellness"
    AFTER_SCHOOL      = "after_school"
    SUMMER_CAMP       = "summer_camp"
    ELITE_PATHWAY     = "elite_pathway"      # Talent pipeline
    ACADEMIC_SPORTS   = "academic_sports"    # Study hall + sport combo
    HEALTH_WELLNESS   = "health_wellness"


class FoundationProgram(Base):
    """
    Community access programs run by NXS Foundation Inc.
    These are subsidized or free — distinct from commercial revenue-generating events.
    """
    __tablename__ = "foundation_programs"

    id:               Mapped[str]             = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name:             Mapped[str]             = mapped_column(String(255), nullable=False)
    category:         Mapped[ProgramCategory] = mapped_column(SAEnum(ProgramCategory), nullable=False)
    sport:            Mapped[str]             = mapped_column(String(100), nullable=True)
    description:      Mapped[str]             = mapped_column(Text, nullable=True)
    target_age_min:   Mapped[int]             = mapped_column(Integer, nullable=True)
    target_age_max:   Mapped[int]             = mapped_column(Integer, nullable=True)
    capacity:         Mapped[int]             = mapped_column(Integer, nullable=True)
    enrolled:         Mapped[int]             = mapped_column(Integer, default=0)
    cost_per_participant: Mapped[Decimal]     = mapped_column(Numeric(8, 2), default=Decimal("0"))  # actual cost
    participant_fee:  Mapped[Decimal]         = mapped_column(Numeric(8, 2), default=Decimal("0"))  # what they pay (often $0)
    subsidy_per_head: Mapped[Decimal]         = mapped_column(Numeric(8, 2), default=Decimal("0"))  # foundation covers
    facility_id:      Mapped[str]             = mapped_column(String, ForeignKey("facilities.id"), nullable=True)
    start_date:       Mapped[date]            = mapped_column(Date, nullable=False)
    end_date:         Mapped[date]            = mapped_column(Date, nullable=False)
    sessions_per_week:Mapped[int]             = mapped_column(Integer, default=1)
    total_sessions:   Mapped[int]             = mapped_column(Integer, nullable=True)
    # Impact tracking
    youth_served:     Mapped[int]             = mapped_column(Integer, default=0)
    scholarships_used:Mapped[int]             = mapped_column(Integer, default=0)
    grant_funded:     Mapped[bool]            = mapped_column(Boolean, default=False)
    grant_id:         Mapped[str]             = mapped_column(String, ForeignKey("grants.id"), nullable=True)
    is_active:        Mapped[bool]            = mapped_column(Boolean, default=True)
    notes:            Mapped[str]             = mapped_column(Text, nullable=True)
    created_at:       Mapped[datetime]        = mapped_column(DateTime(timezone=True), server_default=func.now())


class DonorTier(str, enum.Enum):
    FOUNDING_PATRON   = "founding_patron"    # $100,000+
    CHAMPION          = "champion"            # $25,000–$99,999
    AMBASSADOR        = "ambassador"          # $10,000–$24,999
    ADVOCATE          = "advocate"            # $2,500–$9,999
    SUPPORTER         = "supporter"           # $500–$2,499
    FRIEND            = "friend"              # < $500


class FoundationDonor(Base):
    __tablename__ = "foundation_donors"

    id:               Mapped[str]         = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name:             Mapped[str]         = mapped_column(String(255), nullable=False)
    donor_type:       Mapped[str]         = mapped_column(String(50), default="individual")  # individual / corporate / foundation
    email:            Mapped[str]         = mapped_column(String(255), nullable=True)
    phone:            Mapped[str]         = mapped_column(String(30),  nullable=True)
    address:          Mapped[str]         = mapped_column(Text, nullable=True)
    tier:             Mapped[DonorTier]   = mapped_column(SAEnum(DonorTier), default=DonorTier.FRIEND)
    total_given:      Mapped[Decimal]     = mapped_column(Numeric(12, 2), default=Decimal("0"))
    first_gift_date:  Mapped[date]        = mapped_column(Date, nullable=True)
    last_gift_date:   Mapped[date]        = mapped_column(Date, nullable=True)
    is_recurring:     Mapped[bool]        = mapped_column(Boolean, default=False)
    giving_interests: Mapped[str]         = mapped_column(String(500), nullable=True)  # "youth soccer, scholarships"
    recognition_name: Mapped[str]         = mapped_column(String(255), nullable=True)  # preferred name for wall/report
    anonymous:        Mapped[bool]        = mapped_column(Boolean, default=False)
    notes:            Mapped[str]         = mapped_column(Text, nullable=True)
    is_active:        Mapped[bool]        = mapped_column(Boolean, default=True)
    churn_risk:       Mapped[float]       = mapped_column(Numeric(4, 3), nullable=True)
    created_at:       Mapped[datetime]    = mapped_column(DateTime(timezone=True), server_default=func.now())

    contributions: Mapped[list["DonorContribution"]] = relationship(back_populates="donor", cascade="all, delete-orphan")


class DonorContribution(Base):
    __tablename__ = "donor_contributions"

    id:             Mapped[str]      = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    donor_id:       Mapped[str]      = mapped_column(String, ForeignKey("foundation_donors.id"), nullable=False)
    amount:         Mapped[Decimal]  = mapped_column(Numeric(10, 2), nullable=False)
    gift_date:      Mapped[date]     = mapped_column(Date, nullable=False)
    campaign:       Mapped[str]      = mapped_column(String(255), nullable=True)   # "Giving Tuesday 2026"
    designation:    Mapped[str]      = mapped_column(String(255), nullable=True)   # "Youth Soccer Scholarships"
    payment_method: Mapped[str]      = mapped_column(String(50), nullable=True)
    is_recurring:   Mapped[bool]     = mapped_column(Boolean, default=False)
    acknowledgment_sent: Mapped[bool]= mapped_column(Boolean, default=False)
    notes:          Mapped[str]      = mapped_column(Text, nullable=True)
    created_at:     Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    donor: Mapped["FoundationDonor"] = relationship(back_populates="contributions")


# ── Organizational Structure & Business Plans ──────────────────────────────────
#
# Four legal/operational entities under Shaun Marline's leadership:
#   1. Nexus Domes Inc.          — For-profit LLC, primary operating company
#   2. NXS National Complex      — Physical facility operations (under Nexus Domes)
#   3. NXS Foundation Inc. (LPF) — 501(c)(3) nonprofit charitable arm
#   4. NGP Development           — Real estate / facility development entity
#
# ISG Engineering Project #24688001 | 704 Kirkus Street, Proctor MN 55810

class LegalEntity(str, enum.Enum):
    NEXUS_DOMES   = "nexus_domes_inc"        # For-profit LLC, operating company
    NXS_COMPLEX   = "nxs_national_complex"   # Facility operations division
    LPF_FOUNDATION= "lpf_foundation_inc"     # 501(c)(3) nonprofit
    NGP_DEV       = "ngp_development"        # Real estate & development entity


class EntityStage(str, enum.Enum):
    CONCEPT       = "concept"
    PLANNING      = "planning"
    PRE_LAUNCH    = "pre_launch"
    OPERATIONAL   = "operational"
    EXPANSION     = "expansion"
    MATURE        = "mature"


class OrganizationalEntity(Base):
    """Master record for each legal/operational entity in the NXS ecosystem."""
    __tablename__ = "org_entities"

    id:               Mapped[str]          = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    entity_type:      Mapped[LegalEntity]  = mapped_column(SAEnum(LegalEntity), nullable=False, unique=True)
    legal_name:       Mapped[str]          = mapped_column(String(255), nullable=False)
    dba:              Mapped[str]          = mapped_column(String(255), nullable=True)    # doing-business-as
    entity_structure: Mapped[str]          = mapped_column(String(100), nullable=True)   # LLC / 501c3 / Division
    ein:              Mapped[str]          = mapped_column(String(20), nullable=True)
    stage:            Mapped[EntityStage]  = mapped_column(SAEnum(EntityStage), default=EntityStage.OPERATIONAL)
    parent_entity:    Mapped[str]          = mapped_column(String(255), nullable=True)   # parent org
    address:          Mapped[str]          = mapped_column(Text, nullable=True)
    description:      Mapped[str]          = mapped_column(Text, nullable=True)
    mission:          Mapped[str]          = mapped_column(Text, nullable=True)
    vision:           Mapped[str]          = mapped_column(Text, nullable=True)
    year_founded:     Mapped[int]          = mapped_column(Integer, nullable=True)
    headcount:        Mapped[int]          = mapped_column(Integer, nullable=True)
    annual_revenue:   Mapped[Decimal]      = mapped_column(Numeric(14, 2), nullable=True)
    total_assets:     Mapped[Decimal]      = mapped_column(Numeric(14, 2), nullable=True)
    website:          Mapped[str]          = mapped_column(String(255), nullable=True)
    primary_contact:  Mapped[str]          = mapped_column(String(255), nullable=True)
    primary_email:    Mapped[str]          = mapped_column(String(255), nullable=True)
    notes:            Mapped[str]          = mapped_column(Text, nullable=True)
    is_active:        Mapped[bool]         = mapped_column(Boolean, default=True)
    created_at:       Mapped[datetime]     = mapped_column(DateTime(timezone=True), server_default=func.now())


class BusinessPlanSection(str, enum.Enum):
    EXECUTIVE_SUMMARY    = "executive_summary"
    COMPANY_OVERVIEW     = "company_overview"
    MARKET_ANALYSIS      = "market_analysis"
    COMPETITIVE_ANALYSIS = "competitive_analysis"
    PRODUCTS_SERVICES    = "products_services"
    MARKETING_STRATEGY   = "marketing_strategy"
    OPERATIONS           = "operations"
    MANAGEMENT_TEAM      = "management_team"
    FINANCIAL_PROJECTIONS= "financial_projections"
    FUNDING_REQUEST      = "funding_request"
    EXIT_STRATEGY        = "exit_strategy"
    RISK_ANALYSIS        = "risk_analysis"
    APPENDIX             = "appendix"


class BusinessPlan(Base):
    """Versioned business plan section per entity."""
    __tablename__ = "business_plans"

    id:            Mapped[str]                 = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    entity_type:   Mapped[LegalEntity]         = mapped_column(SAEnum(LegalEntity), nullable=False)
    section:       Mapped[BusinessPlanSection] = mapped_column(SAEnum(BusinessPlanSection), nullable=False)
    version:       Mapped[int]                 = mapped_column(Integer, default=1)
    title:         Mapped[str]                 = mapped_column(String(255), nullable=False)
    content:       Mapped[str]                 = mapped_column(Text, nullable=False)
    ai_generated:  Mapped[bool]                = mapped_column(Boolean, default=False)
    word_count:    Mapped[int]                 = mapped_column(Integer, nullable=True)
    last_reviewed: Mapped[date]                = mapped_column(Date, nullable=True)
    reviewer:      Mapped[str]                 = mapped_column(String(255), nullable=True)
    is_approved:   Mapped[bool]                = mapped_column(Boolean, default=False)
    notes:         Mapped[str]                 = mapped_column(Text, nullable=True)
    created_at:    Mapped[datetime]            = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:    Mapped[datetime]            = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class InitiativeStatus(str, enum.Enum):
    IDENTIFIED  = "identified"
    PLANNING    = "planning"
    ACTIVE      = "active"
    ON_HOLD     = "on_hold"
    COMPLETE    = "complete"
    CANCELLED   = "cancelled"


class InitiativePriority(str, enum.Enum):
    CRITICAL = "critical"
    HIGH     = "high"
    MEDIUM   = "medium"
    LOW      = "low"


class StrategicInitiative(Base):
    """Cross-entity strategic initiative. May span multiple entities."""
    __tablename__ = "strategic_initiatives"

    id:              Mapped[str]               = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title:           Mapped[str]               = mapped_column(String(255), nullable=False)
    description:     Mapped[str]               = mapped_column(Text, nullable=True)
    owner_entity:    Mapped[LegalEntity]        = mapped_column(SAEnum(LegalEntity), nullable=False)
    entities_involved: Mapped[str]             = mapped_column(String(500), nullable=True)  # comma-sep
    status:          Mapped[InitiativeStatus]  = mapped_column(SAEnum(InitiativeStatus), default=InitiativeStatus.IDENTIFIED)
    priority:        Mapped[InitiativePriority]= mapped_column(SAEnum(InitiativePriority), default=InitiativePriority.MEDIUM)
    target_date:     Mapped[date]              = mapped_column(Date, nullable=True)
    completion_date: Mapped[date]              = mapped_column(Date, nullable=True)
    budget_required: Mapped[Decimal]           = mapped_column(Numeric(12, 2), nullable=True)
    budget_approved: Mapped[Decimal]           = mapped_column(Numeric(12, 2), nullable=True)
    kpi_target:      Mapped[str]               = mapped_column(String(500), nullable=True)
    kpi_actual:      Mapped[str]               = mapped_column(String(500), nullable=True)
    progress_pct:    Mapped[int]               = mapped_column(Integer, default=0)
    notes:           Mapped[str]               = mapped_column(Text, nullable=True)
    created_at:      Mapped[datetime]          = mapped_column(DateTime(timezone=True), server_default=func.now())


class DevelopmentPhase(str, enum.Enum):
    FEASIBILITY   = "feasibility"
    DESIGN        = "design"
    PERMITTING    = "permitting"
    CONSTRUCTION  = "construction"
    COMMISSIONING = "commissioning"
    OPERATIONAL   = "operational"


class DevelopmentProjectStatus(str, enum.Enum):
    PIPELINE    = "pipeline"
    ACTIVE      = "active"
    ON_HOLD     = "on_hold"
    COMPLETE    = "complete"
    CANCELLED   = "cancelled"


class DevelopmentProject(Base):
    """
    NGP Development project pipeline.
    Tracks all capital development projects across the NXS campus.
    """
    __tablename__ = "development_projects"

    id:                Mapped[str]                   = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_name:      Mapped[str]                   = mapped_column(String(255), nullable=False)
    entity_type:       Mapped[LegalEntity]           = mapped_column(SAEnum(LegalEntity), default=LegalEntity.NGP_DEV)
    phase:             Mapped[DevelopmentPhase]      = mapped_column(SAEnum(DevelopmentPhase), default=DevelopmentPhase.FEASIBILITY)
    status:            Mapped[DevelopmentProjectStatus] = mapped_column(SAEnum(DevelopmentProjectStatus), default=DevelopmentProjectStatus.PIPELINE)
    description:       Mapped[str]                   = mapped_column(Text, nullable=True)
    sqft:              Mapped[int]                   = mapped_column(Integer, nullable=True)
    total_investment:  Mapped[Decimal]               = mapped_column(Numeric(14, 2), nullable=True)
    spent_to_date:     Mapped[Decimal]               = mapped_column(Numeric(14, 2), nullable=True, default=Decimal("0"))
    projected_revenue: Mapped[Decimal]               = mapped_column(Numeric(14, 2), nullable=True)  # annual
    expected_roi_pct:  Mapped[float]                 = mapped_column(Numeric(6, 2), nullable=True)
    payback_years:     Mapped[float]                 = mapped_column(Numeric(4, 1), nullable=True)
    start_date:        Mapped[date]                  = mapped_column(Date, nullable=True)
    target_completion: Mapped[date]                  = mapped_column(Date, nullable=True)
    actual_completion: Mapped[date]                  = mapped_column(Date, nullable=True)
    # Financing
    financing_sources: Mapped[str]                   = mapped_column(Text, nullable=True)   # JSON string
    # Engineering
    engineer:          Mapped[str]                   = mapped_column(String(255), nullable=True)  # ISG Engineering
    project_number:    Mapped[str]                   = mapped_column(String(100), nullable=True)  # ISG #24688001
    permits:           Mapped[str]                   = mapped_column(String(500), nullable=True)
    # Impact
    jobs_created:      Mapped[int]                   = mapped_column(Integer, nullable=True)
    community_impact:  Mapped[str]                   = mapped_column(Text, nullable=True)
    notes:             Mapped[str]                   = mapped_column(Text, nullable=True)
    is_active:         Mapped[bool]                  = mapped_column(Boolean, default=True)
    created_at:        Mapped[datetime]              = mapped_column(DateTime(timezone=True), server_default=func.now())


# ── Waitlist AI Engine ────────────────────────────────────────────────────────

class WaitlistType(str, enum.Enum):
    COURT      = "court"
    LEAGUE     = "league"
    TOURNAMENT = "tournament"
    MEMBERSHIP = "membership"


class WaitlistStatus(str, enum.Enum):
    WAITING   = "waiting"
    OFFERED   = "offered"
    ACCEPTED  = "accepted"
    DECLINED  = "declined"
    EXPIRED   = "expired"
    NO_SHOW   = "no_show"
    CANCELLED = "cancelled"


class WaitlistMemberTier(str, enum.Enum):
    CHARTER  = "Charter"
    VIP      = "VIP"
    ACTIVE   = "Active"
    STANDARD = "Standard"


class WaitlistOfferMethod(str, enum.Enum):
    SMS   = "sms"
    EMAIL = "email"
    APP   = "app"
    ALL   = "all"


class WaitlistQueue(Base):
    __tablename__ = "waitlist_queue"

    id:               Mapped[str]              = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    queue_ref:        Mapped[str]              = mapped_column(String(16), unique=True, nullable=False)
    member_id:        Mapped[str]              = mapped_column(String(50), nullable=False, index=True)
    member_name:      Mapped[str]              = mapped_column(String(100), nullable=False)
    member_tier:      Mapped[WaitlistMemberTier] = mapped_column(SAEnum(WaitlistMemberTier), default=WaitlistMemberTier.STANDARD)
    waitlist_type:    Mapped[WaitlistType]     = mapped_column(SAEnum(WaitlistType), nullable=False, index=True)
    resource_id:      Mapped[str]              = mapped_column(String(50), nullable=True)
    slot_label:       Mapped[str]              = mapped_column(String(200), nullable=False)
    requested_date:   Mapped[datetime]         = mapped_column(DateTime(timezone=True), nullable=True)
    priority_score:   Mapped[float]            = mapped_column(Numeric(6, 2), default=0.0, index=True)
    tier_weight:      Mapped[float]            = mapped_column(Numeric(6, 2), default=0.0)
    wait_time_bonus:  Mapped[float]            = mapped_column(Numeric(6, 2), default=0.0)
    fairness_penalty: Mapped[float]            = mapped_column(Numeric(6, 2), default=0.0)
    ai_random_factor: Mapped[float]            = mapped_column(Numeric(6, 2), default=0.0)
    recent_wins:      Mapped[int]              = mapped_column(Integer, default=0)
    status:           Mapped[WaitlistStatus]   = mapped_column(SAEnum(WaitlistStatus), default=WaitlistStatus.WAITING, index=True)
    offer_method:     Mapped[WaitlistOfferMethod] = mapped_column(SAEnum(WaitlistOfferMethod), default=WaitlistOfferMethod.ALL)
    joined_at:        Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now())
    offered_at:       Mapped[datetime]         = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at:      Mapped[datetime]         = mapped_column(DateTime(timezone=True), nullable=True)
    offer_expires_at: Mapped[datetime]         = mapped_column(DateTime(timezone=True), nullable=True)
    notes:            Mapped[str]              = mapped_column(Text, nullable=True)
    created_at:       Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:       Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    offers: Mapped[list["WaitlistOffer"]] = relationship(back_populates="queue_entry", cascade="all, delete-orphan")
    events: Mapped[list["WaitlistEvent"]] = relationship(back_populates="queue_entry", cascade="all, delete-orphan")


class WaitlistOffer(Base):
    __tablename__ = "waitlist_offers"

    id:             Mapped[str]      = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    queue_entry_id: Mapped[str]      = mapped_column(String, ForeignKey("waitlist_queue.id", ondelete="CASCADE"), nullable=False, index=True)
    offer_token:    Mapped[str]      = mapped_column(String(80), unique=True, nullable=False, index=True)
    slot_label:     Mapped[str]      = mapped_column(String(200), nullable=False)
    resource_id:    Mapped[str]      = mapped_column(String(50), nullable=True)
    offer_method:   Mapped[str]      = mapped_column(String(10), nullable=False)
    offered_at:     Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at:     Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at:    Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    declined_at:    Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    expired:        Mapped[bool]     = mapped_column(Boolean, default=False)
    accepted:       Mapped[bool]     = mapped_column(Boolean, default=False)
    booking_id:     Mapped[str]      = mapped_column(String(50), nullable=True)

    queue_entry: Mapped["WaitlistQueue"] = relationship(back_populates="offers")


class WaitlistEvent(Base):
    __tablename__ = "waitlist_events"

    id:             Mapped[str]      = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    queue_entry_id: Mapped[str]      = mapped_column(String, ForeignKey("waitlist_queue.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type:     Mapped[str]      = mapped_column(String(50), nullable=False)
    event_detail:   Mapped[str]      = mapped_column(Text, nullable=True)
    triggered_by:   Mapped[str]      = mapped_column(String(100), nullable=True)
    created_at:     Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    queue_entry: Mapped["WaitlistQueue"] = relationship(back_populates="events")


class NoShowRecord(Base):
    __tablename__ = "no_show_records"

    id:             Mapped[str]      = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    member_id:      Mapped[str]      = mapped_column(String(50), nullable=False, index=True)
    booking_ref:    Mapped[str]      = mapped_column(String(50), nullable=False)
    resource_id:    Mapped[str]      = mapped_column(String(50), nullable=True)
    slot_label:     Mapped[str]      = mapped_column(String(200), nullable=False)
    scheduled_at:   Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    released_at:    Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    checkin_window: Mapped[int]      = mapped_column(Integer, default=15)
    auto_released:  Mapped[bool]     = mapped_column(Boolean, default=True)
    penalty_applied: Mapped[bool]    = mapped_column(Boolean, default=False)
    penalty_points: Mapped[int]      = mapped_column(Integer, default=0)


class WaitlistConfig(Base):
    __tablename__ = "waitlist_config"

    id:                       Mapped[str]   = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    waitlist_type:            Mapped[str]   = mapped_column(String(20), unique=True, nullable=False)
    offer_window_minutes:     Mapped[int]   = mapped_column(Integer, default=15)
    checkin_window_minutes:   Mapped[int]   = mapped_column(Integer, default=15)
    max_queue_size:           Mapped[int]   = mapped_column(Integer, default=50)
    allow_overbooking:        Mapped[bool]  = mapped_column(Boolean, default=False)
    overbooking_pct:          Mapped[float] = mapped_column(Numeric(4, 2), default=0.10)
    charter_weight:           Mapped[float] = mapped_column(Numeric(5, 1), default=40.0)
    vip_weight:               Mapped[float] = mapped_column(Numeric(5, 1), default=30.0)
    active_weight:            Mapped[float] = mapped_column(Numeric(5, 1), default=20.0)
    standard_weight:          Mapped[float] = mapped_column(Numeric(5, 1), default=10.0)
    wait_time_bonus_per_hr:   Mapped[float] = mapped_column(Numeric(4, 1), default=3.0)
    fairness_penalty_per_win: Mapped[float] = mapped_column(Numeric(4, 1), default=8.0)
    ai_random_max:            Mapped[float] = mapped_column(Numeric(4, 1), default=8.0)
    is_active:                Mapped[bool]  = mapped_column(Boolean, default=True)
    updated_at:               Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
