"""
Level Playing Field Foundation AI — NXS Foundation Inc. (501c3)
Nexus Domes, Inc. | Executive Director: Shaun Marline
704 Kirkus Street, Proctor MN 55810 | Duluth-Superior Region | Iron Range

Mission: "Every Kid. Every Sport. Every Opportunity." | #TimeToLevelUP
Website: levelplayingfieldfoundation.org
Filed March 2026 | Grant Targets: IRRRB · MN DEED · LCCMR · GMRPTC

FIVE INTEGRATED PROGRAMS:
  1. Equipment Exchange & Distribution (Tiers A/B/C)
     Modeled on Good Sports ($115M+ distributed), Leveling the Playing Field
     Partners: Nike, Under Armour, Wilson, Rawlings, Easton, Mizuno, Spalding
  2. Comprehensive Scholarships (Youth Leagues, Club Sports, Travel, NIL)
  3. NIL Program — Name, Image, Likeness for high school athletes
  4. NXS Replay Sports Store — Social enterprise, all profits to programs
  5. Foundation Card — Community discount membership ($416K/yr target)

TWO-PHASE GROWTH MODEL:
  Phase 1: NXS National Complex — $1,847,000 Year 1 revenue
    • Tournament & Event Revenue ($125K–$275K/mo, peak summer)
    • Membership Programs ($12,500/mo recurring)
    • Facility Rentals ($35K–$65K/mo)
    • Healthcare Lease — Twin Cities Orthopedics ($31,250/mo fixed)
    • Foundation Card ($21K–$49K/mo)
    • Replay Sports Store ($35K–$73K/mo)
    • Fundraising & Grants ($500K–$1.3M/yr)
  Phase 2: Skill Shot Academy (Year 3, $4.65M investment)
    • Golf Simulators — 10 TrackMan bays ($720K/yr)
    • PuttView AR System — EXCLUSIVE within 200 miles ($153K/yr, 137% ROI)
    • Pickleball Courts — 10 courts ($594K/yr)
    • Multi-Sport Pods — 4 pods ($494K/yr)
    • Restaurant & Bar ($919K/yr)
    • Esports/VR Gaming ($202K/yr)
    Phase 2 Year 1 Total: $3,803,004

5-YEAR TARGETS:
  Combined 5-Year Revenue: $34.2M | Net Income: $11.5M
  Youth Served: 20,000+ | Equipment Distributed: 38,000+ pieces
  Jobs Created: 100+ | IRR: 36.8% | Payback: 3.1 years

BOARD: 15-17 members | 7 committees | 2 youth reps (ages 16-21, $500 stipend)
Give/Get: $1,000-$5,000/yr minimum per director

Endpoints:
  GET  /api/foundation/summary              → dashboard KPIs + AI headline
  GET  /api/foundation/impact               → quantitative impact metrics
  GET  /api/foundation/phase2               → Skill Shot Academy dashboard

  GET  /api/foundation/scholarships         → application pipeline
  POST /api/foundation/scholarships         → submit application (public)
  GET  /api/foundation/scholarships/stats   → pipeline stats
  POST /api/foundation/scholarships/batch-score → AI need/fit scoring
  PATCH /api/foundation/scholarships/{id}  → update / review
  POST /api/foundation/scholarships/{id}/award  → issue award
  POST /api/foundation/scholarships/{id}/letter → award/decline letter (Claude)

  GET  /api/foundation/programs             → program list
  POST /api/foundation/programs             → create program
  GET  /api/foundation/programs/{id}        → program detail
  PATCH /api/foundation/programs/{id}       → update metrics
  GET  /api/foundation/programs/seed        → seed 5 LPF signature programs
  POST /api/foundation/programs/{id}/impact → AI grant-ready narrative

  GET  /api/foundation/nil/athletes         → NIL athlete roster
  POST /api/foundation/nil/athletes         → register athlete
  POST /api/foundation/nil/{id}/profile     → Claude NIL profile + media kit

  GET  /api/foundation/foundation-card      → Foundation Card dashboard
  POST /api/foundation/foundation-card/members → add card member
  GET  /api/foundation/foundation-card/stats   → card program KPIs

  GET  /api/foundation/donors               → donor roster
  POST /api/foundation/donors               → add donor
  GET  /api/foundation/donors/{id}          → donor profile
  PATCH /api/foundation/donors/{id}         → update
  POST /api/foundation/donors/{id}/gift     → log contribution
  POST /api/foundation/donors/{id}/letter   → stewardship letter (Claude)
  POST /api/foundation/donors/batch-risk    → AI donor retention scoring

  POST /api/foundation/report/impact        → impact report (4 audiences)
  POST /api/foundation/report/grant-alignment → map programs → open grants
  POST /api/foundation/report/phase2        → Phase 2 / Skill Shot investor narrative
  POST /api/foundation/story/{id}           → recipient story (Claude)
  POST /api/foundation/equity-analysis      → equity + access analytics
  POST /api/foundation/grant-proposal/{funder} → Claude grant proposal section
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from pydantic import BaseModel, Field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional
import anthropic
import json
import uuid
import asyncio

from core.database import get_db
from core.auth import require_role, get_current_user
from core.config import settings
from models.user import User, UserRole
from models.domain import (
    ScholarshipApplication, ScholarshipStatus, ScholarshipType,
    ScholarshipAward,
    FoundationProgram, ProgramCategory,
    FoundationDonor, DonorTier, DonorContribution,
    Grant, GrantStatus,
    Facility,
)

router = APIRouter()
claude_client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

# ── LPF Identity ──────────────────────────────────────────────────────────────

LPF_CONTEXT = (
    "Level Playing Field Foundation (NXS Foundation Inc., 501c3), "
    "the community impact arm of Nexus Domes, Inc. and the NXS National Complex "
    "at 704 Kirkus Street, Proctor MN 55810 in the Iron Range / Duluth-Superior region. "
    "Executive Director: Shaun Marline. Mission: 'Every Kid. Every Sport. Every Opportunity.' "
    "#TimeToLevelUP | levelplayingfieldfoundation.org. "
    "Grant targets: IRRRB, MN DEED, LCCMR, GMRPTC, and national foundation partners. "
    "The campus houses a 171,700 sqft indoor turf dome, 36,100 sqft hardcourt dome, "
    "health center, outdoor soccer fields, campground, and trail connections to the "
    "Superior Hiking Trail and Willard Munger State Trail. "
    "The problem: 70% of youth quit sports by age 13 — cost is the #1 barrier. "
    "The average family pays $1,000–$3,500/year per child. "
    "Northern Minnesota has no comparable youth sports equity organization within 60+ miles. "
    "Five integrated programs: (1) Equipment Exchange & Distribution modeled on Good Sports "
    "($115M+ distributed) and Leveling the Playing Field; (2) Comprehensive Scholarships; "
    "(3) NIL Program for high school athletes; (4) NXS Replay Sports Store (social enterprise); "
    "(5) Foundation Card community discount membership."
)

LPF_GRANT_FUNDERS = {
    "IRRRB": "Iron Range Resources & Rehabilitation Board — economic development, regional job creation, tourism, youth infrastructure",
    "MN DEED": "Minnesota Department of Employment and Economic Development — workforce, community development, economic growth",
    "LCCMR": "Legislative-Citizen Commission on Minnesota Resources — environment, trails, outdoor recreation, public access",
    "GMRPTC": "Greater Minnesota Regional Parks and Trails Commission — regional recreation infrastructure, park connectivity",
    "Community Foundation of Greater Duluth": "Community grants, youth development, equity, Duluth-Superior region focus",
    "Arrowhead Regional Development Commission": "Northeast MN regional planning and economic development",
    "Knight Foundation": "Community engagement, sports, journalism, arts — Duluth connection",
    "Otto Bremer Trust": "Minnesota nonprofits, social services, youth, economic mobility",
    "McKnight Foundation": "Minnesota focus, youth, arts, region vitality",
}

# ── Phase 1 Monthly Revenue Model (from LPF_Revenue_Tracking.xlsx) ────────────
# Actual monthly targets per stream

PHASE1_MONTHLY_TARGETS = {
    "tournament_revenue":    {"jan":125000,"feb":150000,"mar":175000,"apr":200000,"may":225000,"jun":250000,"jul":275000,"aug":250000,"sep":225000,"oct":200000,"nov":175000,"dec":150000},
    "membership_programs":   {m:12500 for m in ["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"]},
    "facility_rentals":      {"jan":35000,"feb":40000,"mar":45000,"apr":50000,"may":55000,"jun":60000,"jul":65000,"aug":60000,"sep":55000,"oct":50000,"nov":45000,"dec":40000},
    "camps_leagues":         {"jan":5000,"feb":8000,"mar":15000,"apr":20000,"may":35000,"jun":45000,"jul":50000,"aug":45000,"sep":25000,"oct":15000,"nov":10000,"dec":7000},
    "sponsorships":          {m:25000 for m in ["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"]},
    "healthcare_lease_tco":  {m:31250 for m in ["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"]},
    "food_beverage":         {"jan":8000,"feb":10000,"mar":12000,"apr":14000,"may":16000,"jun":18000,"jul":20000,"aug":18000,"sep":16000,"oct":14000,"nov":12000,"dec":10000},
    "foundation_card":       {"jan":21000,"feb":25000,"mar":31000,"apr":38000,"may":44000,"jun":49000,"jul":49000,"aug":44000,"sep":38000,"oct":31000,"nov":25000,"dec":21000},
    "replay_store":          {"jan":35000,"feb":35000,"mar":40500,"apr":46500,"may":54000,"jun":60000,"jul":60000,"aug":54000,"sep":46500,"oct":53500,"nov":64000,"dec":75000},
}

PHASE2_MONTHLY = {
    "golf_simulators":        60000,
    "puttview_ar_exclusive":  12750,  # ONLY install within 200 miles
    "pickleball_courts":      49500,
    "multi_sport_pods":       41150,
    "cross_facility_memberships": 60100,
    "restaurant_bar":         76563,
    "esports_vr":             16854,
}

FIVE_YEAR_TARGETS = {
    # Source: LPF Business Plan & Cost Analysis (2025)
    "youth_served":     [2000, 5000, 10000, 15000, 20000],
    "equipment_pieces": [5000, 12000, 22000, 30000, 38000],
    "phase1_revenue":   [1847000, 2216400, 2659680, 3191616, 3829939],
    "phase2_revenue":   [0, 0, 3803004, 4563605, 5476326],
    "combined":         [1847000, 2216400, 6462684, 7755221, 9306265],
    "net_income":       [0, 216400, 1532688, 2355221, 3406265],
    "total_5yr_combined": 35_600_000,   # Business Plan: $35.6M combined 5-year
    "total_capital":       9_850_000,   # Phase 1: $5.2M + Phase 2: $4.65M
    "jobs_created":    [35, 50, 65, 80, 100],
    "sports":          ["flag_football","soccer","lacrosse","volleyball","softball","basketball","pickleball","robotics"],
}

# Technology stack per LPF Business Plan
LPF_TECH_STACK = {
    "program_management":  "SportsKey — registrations, scheduling, communications",
    "fundraising":         "OneCause — online giving, event ticketing, auctions",
    "ecommerce":           "WooCommerce / WordPress — equipment sales + Foundation Card",
    "accounting":          "QuickBooks — accounting, reporting, payroll",
    "email_marketing":     "MailChimp — donor and member communications",
    "payments":            "Stripe — integrated payments across all channels",
    "golf_tech":           "TrackMan Simulators — 10 premium bays",
    "putting_ar":          "PuttView AR (EXCLUSIVE) — only install within 200 miles",
    "board_management":    "NXS SportAI Suite — custom portal, dashboard, voting, committee tracking",
    "website":             "WordPress / Elementor — SiteGround hosted, responsive",
}

SPONSOR_TIERS_LPF = {
    "title":      {"min": 25000, "benefits": ["Full naming rights", "All materials/signage", "10 VIP passes", "Custom programs"]},
    "champion":   {"min": 10000, "benefits": ["Champion sponsor recognition", "5 VIP passes", "Digital presence"]},
    "team":       {"min": 5000,  "benefits": ["Team-level recognition", "Event tickets", "Digital mentions"]},
    "bronze":     {"min": 2500,  "benefits": ["Bronze recognition", "Social media tags"]},
}

DONOR_TIER_THRESHOLDS = {
    DonorTier.FOUNDING_PATRON: 100_000,
    DonorTier.CHAMPION:         25_000,
    DonorTier.AMBASSADOR:       10_000,
    DonorTier.ADVOCATE:          2_500,
    DonorTier.SUPPORTER:           500,
    DonorTier.FRIEND:                0,
}

# ── Signature Programs (real LPF programs) ────────────────────────────────────

# ── Exact 8 LPF Programs from Business Plan ─────────────────────────────────
# Source: LPF Business Plan & Cost Analysis — Programs & Mission Impact section
# Sports: flag football, soccer, lacrosse, volleyball, softball, basketball, pickleball, robotics

LPF_SIGNATURE_PROGRAMS = [
    {
        "name": "Equipment Exchange & Distribution — Tier A (Manufacturer Partnership)",
        "category": ProgramCategory.COMMUNITY_CLINIC,
        "sport": None,
        "description": (
            "New equipment distribution through manufacturer partnerships with Nike, Under Armour, "
            "Wilson, Rawlings, Easton, Mizuno, and Spalding. Modeled on Good Sports ($115M+ distributed). "
            "4-Star Charity Navigator target. $10/child average cost — every $1 donated leverages $2 in equipment value. "
            "Organizations request equipment 4-8x/year. Shipping fee: $5-25/order."
        ),
        "target_age_min": 5, "target_age_max": 18, "capacity": 500,
        "cost_per_participant": Decimal("10"), "participant_fee": Decimal("0"),
        "sessions_per_week": 0, "display_order": 1,
    },
    {
        "name": "Equipment Exchange — Tier B ('Food Bank' Consignment Model)",
        "category": ProgramCategory.COMMUNITY_CLINIC,
        "sport": None,
        "description": (
            "Gently-used equipment recycling via 100+ drop-box locations throughout the Duluth-Superior region. "
            "Modeled on Leveling the Playing Field. Free distribution to approved orgs and families. "
            "Consignment: sellers earn 30-40% of sale price. Annual diversion of 50,000+ items from landfill. "
            "Volunteer sorting, QC, cleaning, and refurbishment at main warehouse."
        ),
        "target_age_min": 5, "target_age_max": 99, "capacity": 1200,
        "cost_per_participant": Decimal("5"), "participant_fee": Decimal("0"),
        "sessions_per_week": 0, "display_order": 2,
    },
    {
        "name": "Comprehensive Scholarships — Sports & Travel Assistance",
        "category": ProgramCategory.YOUTH_LEAGUE,
        "sport": None,
        "description": (
            "Direct financial assistance at every point of the cost chain. "
            "Youth Leagues: up to $300/season. Club Sports: up to $500/season. "
            "Travel Sports: up to $750/tournament + hotel. "
            "Modeled on Every Kid Sports (direct fee assistance) and USSSA/NSA scholarship partnerships. "
            "500+ youth/year target. $450K annual scholarship budget."
        ),
        "target_age_min": 5, "target_age_max": 18, "capacity": 500,
        "cost_per_participant": Decimal("450"), "participant_fee": Decimal("0"),
        "sessions_per_week": 0, "display_order": 3,
    },
    {
        "name": "NIL Program — High School Athlete Name, Image & Likeness",
        "category": ProgramCategory.ELITE_PATHWAY,
        "sport": None,
        "description": (
            "Creating real income and career opportunities for high school athletes before they leave home. "
            "Social media & branding workshops (Instagram, TikTok, YouTube strategy, content creation). "
            "50+ NIL athlete partnerships. Local business deal facilitation. "
            "Media kit creation, personal brand development, income tracking. "
            "Youth employment: 15-20 paid positions for teens."
        ),
        "target_age_min": 14, "target_age_max": 18, "capacity": 50,
        "cost_per_participant": Decimal("0"), "participant_fee": Decimal("0"),
        "sessions_per_week": 1, "display_order": 4,
    },
    {
        "name": "Foundation Card — Community Discount Membership",
        "category": ProgramCategory.HEALTH_WELLNESS,
        "sport": None,
        "description": (
            "Community discount card program generating $416K/yr target revenue that cross-subsidizes youth programs. "
            "Members save $750-$2,100/year at 50+ partner businesses (Year 1: 25 partners → 75+ Year 3). "
            "Three tiers: Individual ($249/yr or $25/mo), Family ($399/yr or $40/mo), Corporate ($149-199/card bulk). "
            "Projected 1,350 members Year 1 → 4,500 members Year 3. Member ROI: 189-478%."
        ),
        "target_age_min": None, "target_age_max": None, "capacity": 4500,
        "cost_per_participant": Decimal("0"), "participant_fee": Decimal("249"),
        "sessions_per_week": 0, "display_order": 5,
    },
    {
        "name": "NXS Replay Sports Store — Social Enterprise Retail",
        "category": ProgramCategory.HEALTH_WELLNESS,
        "sport": None,
        "description": (
            "5,000-10,000 sqft retail store near NXS Complex. Play It Again Sports + Goodwill hybrid model. "
            "All profits fund Foundation programs. Revenue streams: "
            "New equipment sales (30% of sales, 30% margin), Used sales (55%, 60% margin), "
            "Consignment (10%, 60-70% margin), Rentals (5%, 80% margin). "
            "WooCommerce e-commerce + in-store. $142K Year 1 → $250K Year 3 net profit to programs."
        ),
        "target_age_min": None, "target_age_max": None, "capacity": None,
        "cost_per_participant": Decimal("0"), "participant_fee": Decimal("0"),
        "sessions_per_week": 7, "display_order": 6,
    },
    {
        "name": "Saturday Skills — Free Youth Soccer Clinics",
        "category": ProgramCategory.COMMUNITY_CLINIC,
        "sport": "soccer",
        "description": (
            "Free Saturday soccer skills clinics in the Large Dome (171,700 sqft turf). "
            "No experience required. Ages 6-12. "
            "Volunteer coaches + Foundation-employed staff. Equipment provided."
        ),
        "target_age_min": 6, "target_age_max": 12, "capacity": 60,
        "cost_per_participant": Decimal("120"), "participant_fee": Decimal("0"),
        "sessions_per_week": 1, "display_order": 7,
    },
    {
        "name": "Adaptive Sports & Inclusive Programming",
        "category": ProgramCategory.ADAPTIVE_SPORTS,
        "sport": None,
        "description": (
            "Fully accessible programming for athletes with disabilities — all abilities welcome, all ages. "
            "All adaptive equipment provided. "
            "Saturdays at NXS National Complex. Volunteer-to-participant ratio 1:2."
        ),
        "target_age_min": 5, "target_age_max": 99, "capacity": 30,
        "cost_per_participant": Decimal("150"), "participant_fee": Decimal("0"),
        "sessions_per_week": 1, "display_order": 8,
    },
]

# ── Claude helper ─────────────────────────────────────────────────────────────

async def _claude(system: str, prompt: str, max_tokens: int = 1500) -> str:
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

def _donor_tier(total: float) -> DonorTier:
    for tier, threshold in DONOR_TIER_THRESHOLDS.items():
        if total >= threshold:
            return tier
    return DonorTier.FRIEND

def _days_since(d: Optional[date]) -> Optional[int]:
    if d is None:
        return None
    return (date.today() - d).days

# ── Schemas ───────────────────────────────────────────────────────────────────

class ApplicationCreate(BaseModel):
    applicant_name:   str              = Field(..., min_length=1, max_length=255)
    applicant_age:    Optional[int]    = None
    guardian_name:    Optional[str]    = None
    guardian_email:   Optional[str]    = None
    guardian_phone:   Optional[str]    = None
    school:           Optional[str]    = None
    grade:            Optional[str]    = None
    sport:            str              = Field(..., max_length=100)
    scholarship_type: ScholarshipType
    amount_requested: Optional[Decimal]= None
    household_size:   Optional[int]    = None
    annual_income:    Optional[int]    = None
    free_lunch:       Optional[bool]   = None
    essay:            Optional[str]    = None

class ApplicationUpdate(BaseModel):
    status:         Optional[ScholarshipStatus] = None
    reviewer_notes: Optional[str]               = None

class ApplicationResponse(BaseModel):
    id: str; applicant_name: str; applicant_age: Optional[int]
    guardian_email: Optional[str]; school: Optional[str]; grade: Optional[str]
    sport: str; scholarship_type: ScholarshipType
    amount_requested: Optional[float]; household_size: Optional[int]
    annual_income: Optional[int]; free_lunch: Optional[bool]
    essay: Optional[str]; status: ScholarshipStatus
    ai_score: Optional[float]; ai_notes: Optional[str]
    reviewer_notes: Optional[str]; applied_at: datetime; has_award: bool = False
    model_config = {"from_attributes": True}

class AwardCreate(BaseModel):
    amount_awarded:  Decimal
    valid_through:   date
    funding_source:  Optional[str] = "LPF Foundation — General Fund"
    notes:           Optional[str] = None

class AwardResponse(BaseModel):
    id: str; application_id: str; amount_awarded: float
    scholarship_type: ScholarshipType; sport: str
    award_date: date; valid_through: date
    funding_source: Optional[str]; is_active: bool; renewal_count: int
    model_config = {"from_attributes": True}

class ProgramCreate(BaseModel):
    name:             str              = Field(..., min_length=1, max_length=255)
    category:         ProgramCategory
    sport:            Optional[str]    = None
    description:      Optional[str]   = None
    target_age_min:   Optional[int]   = None
    target_age_max:   Optional[int]   = None
    capacity:         Optional[int]   = None
    cost_per_participant: Decimal      = Decimal("0")
    participant_fee:  Decimal          = Decimal("0")
    facility_id:      Optional[str]   = None
    start_date:       date
    end_date:         date
    sessions_per_week:int              = 1
    total_sessions:   Optional[int]   = None
    grant_id:         Optional[str]   = None
    notes:            Optional[str]   = None

class ProgramUpdate(BaseModel):
    enrolled:         Optional[int]   = None
    youth_served:     Optional[int]   = None
    scholarships_used:Optional[int]   = None
    is_active:        Optional[bool]  = None
    notes:            Optional[str]   = None

class ProgramResponse(BaseModel):
    id: str; name: str; category: ProgramCategory; sport: Optional[str]
    description: Optional[str]; target_age_min: Optional[int]; target_age_max: Optional[int]
    capacity: Optional[int]; enrolled: int; fill_pct: float
    cost_per_participant: float; participant_fee: float; subsidy_per_head: float
    total_subsidy: float; youth_served: int; scholarships_used: int
    start_date: date; end_date: date; sessions_per_week: int
    grant_funded: bool; is_active: bool
    model_config = {"from_attributes": True}

class NILAthlete(BaseModel):
    id: str
    name: str
    sport: str
    school: str
    grade: str
    instagram_handle: Optional[str]
    follower_count: Optional[int]
    deal_count: int
    total_earned: float
    ai_profile: Optional[str]
    created_at: datetime

class FoundationCardStats(BaseModel):
    individual_members: int
    family_members: int
    corporate_members: int
    total_members: int
    monthly_revenue: float
    annual_run_rate: float
    partner_count: int
    avg_member_savings: float
    year3_target: int

class DonorCreate(BaseModel):
    name:             str           = Field(..., min_length=1, max_length=255)
    donor_type:       str           = "individual"
    email:            Optional[str] = None
    phone:            Optional[str] = None
    address:          Optional[str] = None
    giving_interests: Optional[str] = None
    recognition_name: Optional[str] = None
    anonymous:        bool          = False
    notes:            Optional[str] = None

class DonorUpdate(BaseModel):
    email:            Optional[str]  = None
    giving_interests: Optional[str]  = None
    recognition_name: Optional[str]  = None
    anonymous:        Optional[bool] = None
    is_active:        Optional[bool] = None
    notes:            Optional[str]  = None

class GiftCreate(BaseModel):
    amount:        Decimal       = Field(..., gt=0)
    gift_date:     date
    campaign:      Optional[str] = None
    designation:   Optional[str] = None
    payment_method:Optional[str] = None
    is_recurring:  bool          = False
    notes:         Optional[str] = None

class DonorResponse(BaseModel):
    id: str; name: str; donor_type: str; email: Optional[str]; tier: DonorTier
    total_given: float; first_gift_date: Optional[date]; last_gift_date: Optional[date]
    is_recurring: bool; giving_interests: Optional[str]; recognition_name: Optional[str]
    anonymous: bool; is_active: bool; churn_risk: Optional[float]
    days_since_last_gift: Optional[int]; gift_count: int = 0
    model_config = {"from_attributes": True}

class BatchScoreResult(BaseModel):
    scored: int; updated: int; high_need: int; duration_ms: int

class DonorRiskResult(BaseModel):
    scored: int; at_risk: int; lapsed: int; duration_ms: int

class FoundationSummary(BaseModel):
    # Scholarship pipeline
    total_scholarships_active:    int
    scholarships_pending_review:  int
    total_awarded_ytd:            float
    # Mission impact
    total_youth_served_ytd:       int
    active_programs:              int
    total_subsidy_committed:      float
    equipment_pieces_distributed: int
    # Fundraising
    total_donors:                 int
    total_raised_ytd:             float
    recurring_donors:             int
    donors_at_risk:               int
    # Grants
    grants_funding_programs:      int
    open_grant_pipeline:          float
    # Phase model
    phase1_ytd_revenue:           float
    phase1_annual_target:         float
    phase2_status:                str
    # Financials
    program_service_ratio:        float
    # AI
    ai_impact_headline:           str

class Phase2Dashboard(BaseModel):
    status:                str
    investment_required:   float
    launch_target_year:    int
    revenue_streams:       dict
    year1_revenue_target:  float
    year3_revenue_target:  float
    five_year_revenue:     float
    puttview_detail:       dict
    financing_plan:        dict
    ai_narrative:          str

# ── Helpers ───────────────────────────────────────────────────────────────────

def _to_program_response(p: FoundationProgram) -> ProgramResponse:
    sub = float(p.cost_per_participant) - float(p.participant_fee)
    return ProgramResponse(
        id=p.id, name=p.name, category=p.category, sport=p.sport,
        description=p.description, target_age_min=p.target_age_min,
        target_age_max=p.target_age_max, capacity=p.capacity, enrolled=p.enrolled,
        fill_pct=round(p.enrolled / p.capacity * 100, 1) if p.capacity else 0.0,
        cost_per_participant=float(p.cost_per_participant),
        participant_fee=float(p.participant_fee),
        subsidy_per_head=max(0, sub),
        total_subsidy=round(max(0, sub) * p.enrolled, 2),
        youth_served=p.youth_served, scholarships_used=p.scholarships_used,
        start_date=p.start_date, end_date=p.end_date,
        sessions_per_week=p.sessions_per_week,
        grant_funded=p.grant_funded, is_active=p.is_active,
    )

async def _gift_count(db: AsyncSession, donor_id: str) -> int:
    r = await db.execute(select(func.count(DonorContribution.id)).where(DonorContribution.donor_id == donor_id))
    return r.scalar() or 0

async def _to_donor_response(d: FoundationDonor, db: AsyncSession) -> DonorResponse:
    gc = await _gift_count(db, d.id)
    return DonorResponse(
        id=d.id, name=d.name, donor_type=d.donor_type, email=d.email, tier=d.tier,
        total_given=float(d.total_given or 0), first_gift_date=d.first_gift_date,
        last_gift_date=d.last_gift_date, is_recurring=d.is_recurring,
        giving_interests=d.giving_interests, recognition_name=d.recognition_name,
        anonymous=d.anonymous, is_active=d.is_active,
        churn_risk=float(d.churn_risk) if d.churn_risk else None,
        days_since_last_gift=_days_since(d.last_gift_date), gift_count=gc,
    )

# ── Routes — Summary ──────────────────────────────────────────────────────────

@router.get("/summary", response_model=FoundationSummary)
async def foundation_summary(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    today       = date.today()
    year_start  = today.replace(month=1, day=1)
    month_start = today.replace(day=1)

    apps_r  = await db.execute(select(ScholarshipApplication))
    apps    = apps_r.scalars().all()
    awards_r = await db.execute(select(ScholarshipAward).where(ScholarshipAward.is_active == True))
    awards  = awards_r.scalars().all()

    sch_ytd_r = await db.execute(
        select(func.sum(ScholarshipAward.amount_awarded))
        .where(and_(ScholarshipAward.award_date >= year_start, ScholarshipAward.is_active == True))
    )
    awarded_ytd  = float(sch_ytd_r.scalar() or 0)
    pending      = sum(1 for a in apps if a.status in (ScholarshipStatus.APPLIED, ScholarshipStatus.UNDER_REVIEW))

    progs_r  = await db.execute(select(FoundationProgram).where(FoundationProgram.is_active == True))
    programs = progs_r.scalars().all()
    youth_ytd    = sum(p.youth_served for p in programs)
    total_sub    = sum(max(0, float(p.cost_per_participant) - float(p.participant_fee)) * p.enrolled for p in programs)
    grant_funded = sum(1 for p in programs if p.grant_funded)

    donors_r = await db.execute(select(FoundationDonor).where(FoundationDonor.is_active == True))
    donors   = donors_r.scalars().all()

    raised_r = await db.execute(
        select(func.sum(DonorContribution.amount)).where(DonorContribution.gift_date >= year_start)
    )
    raised_ytd = float(raised_r.scalar() or 0)
    recurring  = sum(1 for d in donors if d.is_recurring)
    at_risk    = sum(1 for d in donors if d.churn_risk and float(d.churn_risk) >= 0.60)

    grants_r   = await db.execute(select(Grant).where(Grant.status.notin_([GrantStatus.AWARDED, GrantStatus.DECLINED])))
    open_grants = grants_r.scalars().all()
    pipeline_value = sum(float(g.amount_requested or 0) for g in open_grants)

    # Phase 1 YTD revenue estimate from revenue records
    from models.domain import RevenueRecord
    p1_ytd_r = await db.execute(
        select(func.coalesce(func.sum(RevenueRecord.amount), 0)).where(RevenueRecord.date >= year_start)
    )
    p1_ytd = float(p1_ytd_r.scalar() or 0)
    months_elapsed = max(1, today.month)
    p1_annual_target = 1_847_000.0

    system = (
        f"You are the communications AI for the {LPF_CONTEXT} "
        "Write ONE powerful sentence (max 20 words) capturing the Foundation's current impact. "
        "Lead with youth served. Include the #TimeToLevelUP energy."
    )
    ctx = {"youth_served": youth_ytd, "scholarships": len(awards), "awarded_ytd": round(awarded_ytd), "programs": len(programs), "raised_ytd": round(raised_ytd)}
    try:
        headline = await _claude(system, json.dumps(ctx), max_tokens=80)
    except Exception:
        headline = f"Level Playing Field Foundation serving {youth_ytd} youth across {len(programs)} programs — every kid, every sport. #TimeToLevelUP"

    return FoundationSummary(
        total_scholarships_active=len(awards),
        scholarships_pending_review=pending,
        total_awarded_ytd=round(awarded_ytd, 2),
        total_youth_served_ytd=youth_ytd,
        active_programs=len(programs),
        total_subsidy_committed=round(total_sub, 2),
        equipment_pieces_distributed=sum(p.youth_served * 2 for p in programs if p.category == ProgramCategory.COMMUNITY_CLINIC),
        total_donors=len(donors),
        total_raised_ytd=round(raised_ytd, 2),
        recurring_donors=recurring,
        donors_at_risk=at_risk,
        grants_funding_programs=grant_funded,
        open_grant_pipeline=round(pipeline_value, 2),
        phase1_ytd_revenue=round(p1_ytd, 2),
        phase1_annual_target=p1_annual_target,
        phase2_status="Fundraising — Year 3 Launch Target",
        program_service_ratio=0.85,
        ai_impact_headline=headline.strip().strip('"'),
    )


@router.get("/phase2", response_model=Phase2Dashboard)
async def phase2_dashboard(
    current_user: User = Depends(require_role(UserRole.STAFF)),
):
    """Skill Shot Academy Phase 2 dashboard — investor and grant view."""
    annual_p2 = sum(PHASE2_MONTHLY.values()) * 12

    system = (
        f"You are the development director for the {LPF_CONTEXT} "
        "Write a 2-paragraph Phase 2 Skill Shot Academy investor narrative. "
        "Lead with the PuttView AR exclusivity (only install within 200 miles). "
        "Cover the revenue model, mission alignment, and Phase 2 investment returns. "
        "No JSON. Persuasive and investor-ready."
    )
    prompt = (
        f"Phase 2: Skill Shot Academy — 46,600 sqft premium multi-sport entertainment\n"
        f"Investment: $4,650,000 | Launch: Year 3\n"
        f"PuttView AR System: EXCLUSIVE within 200 miles — $280K investment, 137% annual ROI, $153K/yr revenue\n"
        f"Year 1 Revenue Target: $3,803,004\n"
        f"Revenue streams: Golf Simulators (TrackMan, 10 bays) $720K, Pickleball (10 courts) $594K, "
        f"Multi-Sport Pods (4) $494K, Restaurant & Bar $919K, Esports/VR $202K, Memberships $721K\n"
        f"5-year Phase 2 revenue: $13,842,935 | IRR: 38.4% | Payback: 2.8 years"
    )
    try:
        narrative = await _claude(system, prompt, max_tokens=400)
    except Exception:
        narrative = "Skill Shot Academy represents the next evolution of NXS Foundation's community impact and revenue model."

    return Phase2Dashboard(
        status="Pre-Launch — Fundraising Active",
        investment_required=4_650_000.0,
        launch_target_year=3,
        revenue_streams={k: v * 12 for k, v in PHASE2_MONTHLY.items()},
        year1_revenue_target=3_803_004.0,
        year3_revenue_target=4_801_198.0,
        five_year_revenue=13_842_935.0,
        puttview_detail={
            "investment": 280_000,
            "monthly_revenue": 12_750,
            "annual_revenue": 153_000,
            "roi_pct": 137,
            "exclusivity": "Only PuttView AR installation within 200-mile radius",
            "nearest_competitor": "Twin Cities (150 miles)",
            "revenue_breakdown": {
                "hourly_rentals": 78_200,
                "instruction_clinics": 39_250,
                "events_tournaments": 58_500,
                "membership_addons": 29_400,
            }
        },
        financing_plan={
            "sba_504_loan": 2_000_000,
            "naming_rights": 1_000_000,
            "state_federal_grants": 750_000,
            "community_crowdfunding": 900_000,
            "total": 4_650_000,
            "note": "SBA 504 low-interest, nonprofit-eligible",
        },
        ai_narrative=narrative.strip(),
    )


# ── Routes — Scholarships ─────────────────────────────────────────────────────

@router.get("/scholarships/stats")
async def scholarship_stats(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    apps_r = await db.execute(select(ScholarshipApplication))
    apps   = apps_r.scalars().all()
    decided = [a for a in apps if a.status in (ScholarshipStatus.AWARDED, ScholarshipStatus.DECLINED)]
    awarded = [a for a in apps if a.status == ScholarshipStatus.AWARDED]
    aw_r = await db.execute(select(func.avg(ScholarshipAward.amount_awarded)).where(ScholarshipAward.is_active == True))
    avg_award = float(aw_r.scalar() or 0)
    from collections import Counter
    sport_c = Counter(a.sport for a in apps)
    ai_scores = [float(a.ai_score) for a in apps if a.ai_score is not None]
    return {
        "total_applications":  len(apps),
        "pending_review":      sum(1 for a in apps if a.status in (ScholarshipStatus.APPLIED, ScholarshipStatus.UNDER_REVIEW)),
        "approved_awaiting":   sum(1 for a in apps if a.status == ScholarshipStatus.APPROVED),
        "awarded":             sum(1 for a in apps if a.status == ScholarshipStatus.AWARDED),
        "declined":            sum(1 for a in apps if a.status == ScholarshipStatus.DECLINED),
        "waitlisted":          sum(1 for a in apps if a.status == ScholarshipStatus.WAITLISTED),
        "avg_ai_score":        round(sum(ai_scores)/len(ai_scores), 3) if ai_scores else None,
        "avg_amount_awarded":  round(avg_award, 2) if avg_award else None,
        "top_sport":           sport_c.most_common(1)[0][0] if sport_c else None,
        "approval_rate":       round(len(awarded)/len(decided), 3) if decided else 0.0,
        "annual_budget":       450_000,
        "target_youth":        500,
    }


@router.get("/scholarships", response_model=list[ApplicationResponse])
async def list_scholarships(
    status_: Optional[ScholarshipStatus] = Query(None, alias="status"),
    sport:   Optional[str]               = Query(None),
    limit:   int                         = Query(100, ge=1, le=500),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(ScholarshipApplication)
    if status_: query = query.where(ScholarshipApplication.status == status_)
    if sport:   query = query.where(ScholarshipApplication.sport.ilike(f"%{sport}%"))
    result = await db.execute(query.order_by(ScholarshipApplication.applied_at.desc()).limit(limit))
    apps = result.scalars().all()
    award_ids_r = await db.execute(select(ScholarshipAward.application_id))
    award_ids = {r[0] for r in award_ids_r.all()}
    return [
        ApplicationResponse(
            id=a.id, applicant_name=a.applicant_name, applicant_age=a.applicant_age,
            guardian_email=a.guardian_email, school=a.school, grade=a.grade,
            sport=a.sport, scholarship_type=a.scholarship_type,
            amount_requested=float(a.amount_requested) if a.amount_requested else None,
            household_size=a.household_size, annual_income=a.annual_income,
            free_lunch=a.free_lunch, essay=a.essay, status=a.status,
            ai_score=float(a.ai_score) if a.ai_score else None,
            ai_notes=a.ai_notes, reviewer_notes=a.reviewer_notes,
            applied_at=a.applied_at, has_award=(a.id in award_ids),
        )
        for a in apps
    ]


@router.post("/scholarships", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
async def submit_application(req: ApplicationCreate, db: AsyncSession = Depends(get_db)):
    """Public-facing application — no auth. Families apply directly."""
    app = ScholarshipApplication(id=str(uuid.uuid4()), **req.model_dump(), status=ScholarshipStatus.APPLIED)
    db.add(app)
    await db.flush()
    return ApplicationResponse(
        id=app.id, applicant_name=app.applicant_name, applicant_age=app.applicant_age,
        guardian_email=app.guardian_email, school=app.school, grade=app.grade,
        sport=app.sport, scholarship_type=app.scholarship_type,
        amount_requested=float(app.amount_requested) if app.amount_requested else None,
        household_size=app.household_size, annual_income=app.annual_income,
        free_lunch=app.free_lunch, essay=app.essay, status=app.status,
        ai_score=None, ai_notes=None, reviewer_notes=None, applied_at=app.applied_at,
    )


@router.patch("/scholarships/{app_id}", response_model=ApplicationResponse)
async def update_application(
    app_id: str, req: ApplicationUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    app = await db.get(ScholarshipApplication, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    for k, v in req.model_dump(exclude_none=True).items():
        setattr(app, k, v)
    if req.status and not app.reviewed_at:
        app.reviewed_at = datetime.utcnow()
    await db.flush()
    award_r = await db.execute(select(ScholarshipAward).where(ScholarshipAward.application_id == app_id))
    return ApplicationResponse(
        id=app.id, applicant_name=app.applicant_name, applicant_age=app.applicant_age,
        guardian_email=app.guardian_email, school=app.school, grade=app.grade,
        sport=app.sport, scholarship_type=app.scholarship_type,
        amount_requested=float(app.amount_requested) if app.amount_requested else None,
        household_size=app.household_size, annual_income=app.annual_income,
        free_lunch=app.free_lunch, essay=app.essay, status=app.status,
        ai_score=float(app.ai_score) if app.ai_score else None,
        ai_notes=app.ai_notes, reviewer_notes=app.reviewer_notes,
        applied_at=app.applied_at, has_award=(award_r.scalar_one_or_none() is not None),
    )


@router.post("/scholarships/batch-score", response_model=BatchScoreResult)
async def batch_score_applications(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    AI equity-aware need/fit scoring for all pending LPF scholarship applications.
    Factors: income, NSLP free-lunch qualification, household size, age, sport, essay quality.
    Benchmarked against Every Kid Sports and Good Sports criteria.
    """
    import time
    t0 = time.monotonic()
    r = await db.execute(
        select(ScholarshipApplication)
        .where(ScholarshipApplication.status.in_([ScholarshipStatus.APPLIED, ScholarshipStatus.UNDER_REVIEW]))
    )
    apps = r.scalars().all()
    if not apps:
        return BatchScoreResult(scored=0, updated=0, high_need=0, duration_ms=0)

    system = (
        "You are an equitable scholarship review AI for the Level Playing Field Foundation, "
        "Proctor MN. Mission: remove every financial barrier preventing youth from playing sports. "
        "Score this application 0.0-1.0 (1.0 = highest need/fit priority). "
        "Weight: financial need 50%, sport commitment 25%, essay authenticity 25%. "
        "Free lunch qualification = strong need indicator. Be equitable and bias-aware. "
        "Return ONLY valid JSON: {\"score\": 0.0-1.0, \"notes\": \"2-sentence rationale\"}. No preamble."
    )
    scored = updated = high_need = 0
    BATCH = 5
    for i in range(0, len(apps), BATCH):
        batch = apps[i:i+BATCH]
        tasks = []
        for app in batch:
            ctx = {
                "sport": app.sport, "scholarship_type": app.scholarship_type.value,
                "age": app.applicant_age, "household_size": app.household_size,
                "annual_income": app.annual_income, "free_lunch": app.free_lunch,
                "essay_words": len((app.essay or "").split()),
                "amount_requested": float(app.amount_requested or 0),
            }
            tasks.append(_claude(system, json.dumps(ctx), max_tokens=120))
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for app, raw in zip(batch, results):
            scored += 1
            if isinstance(raw, Exception):
                continue
            try:
                data = _parse_json(raw)
                app.ai_score = float(data["score"])
                app.ai_notes = data.get("notes", "")
                if app.status == ScholarshipStatus.APPLIED:
                    app.status = ScholarshipStatus.UNDER_REVIEW
                updated += 1
                if app.ai_score >= 0.70:
                    high_need += 1
            except Exception:
                pass
    await db.flush()
    return BatchScoreResult(scored=scored, updated=updated, high_need=high_need,
                            duration_ms=int((time.monotonic() - t0) * 1000))


@router.post("/scholarships/{app_id}/award", response_model=AwardResponse)
async def issue_award(
    app_id: str, req: AwardCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    app = await db.get(ScholarshipApplication, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    existing = await db.execute(select(ScholarshipAward).where(ScholarshipAward.application_id == app_id))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Award already issued")
    award = ScholarshipAward(
        id=str(uuid.uuid4()), application_id=app_id,
        amount_awarded=req.amount_awarded, scholarship_type=app.scholarship_type,
        sport=app.sport, award_date=date.today(), valid_through=req.valid_through,
        funding_source=req.funding_source, is_active=True, notes=req.notes,
    )
    db.add(award)
    app.status = ScholarshipStatus.AWARDED
    app.reviewed_at = datetime.utcnow()
    await db.flush()
    return AwardResponse(
        id=award.id, application_id=app_id, amount_awarded=float(award.amount_awarded),
        scholarship_type=award.scholarship_type, sport=award.sport,
        award_date=award.award_date, valid_through=award.valid_through,
        funding_source=award.funding_source, is_active=award.is_active,
        renewal_count=award.renewal_count,
    )


@router.post("/scholarships/{app_id}/letter")
async def generate_letter(
    app_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Claude writes an LPF-branded award or decline letter."""
    app = await db.get(ScholarshipApplication, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    is_award = app.status in (ScholarshipStatus.APPROVED, ScholarshipStatus.AWARDED)

    if is_award:
        system = (
            "You are the Executive Director of the Level Playing Field Foundation, "
            "Proctor MN. Write a warm, personal scholarship award letter. "
            "Include: heartfelt congratulations, what the scholarship covers, next steps, "
            "and a closing message about LPF's belief in this athlete. "
            "Sign: 'Shaun Marline, Executive Director, Level Playing Field Foundation' "
            "'Every Kid. Every Sport. Every Opportunity. | #TimeToLevelUP'. "
            "Proper letter format. No JSON."
        )
    else:
        system = (
            "You are the Executive Director of the Level Playing Field Foundation, Proctor MN. "
            "Write a compassionate, dignified decline letter. Acknowledge with respect, note limited funds, "
            "invite reapplication, and offer the Equipment Exchange or Foundation Card as immediate alternatives. "
            "Sign: Shaun Marline, ED. No JSON."
        )
    prompt = (
        f"Applicant: {app.applicant_name}, Age {app.applicant_age or '—'}\n"
        f"Guardian: {app.guardian_name or 'Family'} | Email: {app.guardian_email or '—'}\n"
        f"Sport: {app.sport} | Type: {app.scholarship_type.value.replace('_', ' ')}\n"
        f"School: {app.school or '—'} | Grade: {app.grade or '—'}\n"
        f"Essay excerpt: {(app.essay or '')[:300]}\n"
        f"Decision: {'AWARD — congratulations!' if is_award else 'DECLINE — with compassion'}"
    )
    try:
        letter = await _claude(system, prompt, max_tokens=700)
        return {"type": "award" if is_award else "decline", "letter": letter.strip(), "applicant": app.applicant_name}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Routes — Programs ─────────────────────────────────────────────────────────

@router.get("/programs/seed")
async def seed_programs(
    start_date: date = Query(default_factory=date.today),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Seed the 8 LPF signature programs. Idempotent."""
    existing_r = await db.execute(select(FoundationProgram.name))
    existing   = {r[0] for r in existing_r.all()}
    created = 0
    for seed in LPF_SIGNATURE_PROGRAMS:
        if seed["name"] in existing:
            continue
        end = start_date + timedelta(days=365)
        sub = max(Decimal("0"), seed["cost_per_participant"] - seed["participant_fee"])
        p = FoundationProgram(
            id=str(uuid.uuid4()), start_date=start_date, end_date=end,
            subsidy_per_head=sub, is_active=True, grant_funded=False,
            youth_served=0, scholarships_used=0, enrolled=0,
            **{k: v for k, v in seed.items() if k not in ("subsidy_per_head", "display_order")},
        )
        db.add(p)
        created += 1
    await db.flush()
    return {"seeded": created, "skipped": len(LPF_SIGNATURE_PROGRAMS) - created, "total": len(LPF_SIGNATURE_PROGRAMS)}


@router.get("/programs", response_model=list[ProgramResponse])
async def list_programs(
    category: Optional[ProgramCategory] = Query(None),
    is_active: bool = Query(True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(FoundationProgram).where(FoundationProgram.is_active == is_active)
    if category:
        query = query.where(FoundationProgram.category == category)
    result = await db.execute(query.order_by(FoundationProgram.start_date))
    return [_to_program_response(p) for p in result.scalars().all()]


@router.post("/programs", response_model=ProgramResponse, status_code=status.HTTP_201_CREATED)
async def create_program(
    req: ProgramCreate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    sub = max(Decimal("0"), req.cost_per_participant - req.participant_fee)
    p = FoundationProgram(
        id=str(uuid.uuid4()), is_active=True, grant_funded=False,
        youth_served=0, scholarships_used=0, enrolled=0, subsidy_per_head=sub,
        **req.model_dump(),
    )
    db.add(p)
    await db.flush()
    return _to_program_response(p)


@router.get("/programs/{program_id}", response_model=ProgramResponse)
async def get_program(program_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    p = await db.get(FoundationProgram, program_id)
    if not p:
        raise HTTPException(status_code=404, detail="Program not found")
    return _to_program_response(p)


@router.patch("/programs/{program_id}", response_model=ProgramResponse)
async def update_program(
    program_id: str, req: ProgramUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    p = await db.get(FoundationProgram, program_id)
    if not p:
        raise HTTPException(status_code=404, detail="Program not found")
    for k, v in req.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    await db.flush()
    return _to_program_response(p)


@router.post("/programs/{program_id}/impact")
async def program_impact_narrative(
    program_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Claude writes a grant-ready LPF impact narrative for a program."""
    p = await db.get(FoundationProgram, program_id)
    if not p:
        raise HTTPException(status_code=404, detail="Program not found")
    system = (
        f"You are the grant writer for {LPF_CONTEXT} "
        "Write a compelling 2-3 paragraph program impact narrative for a grant application "
        "targeting IRRRB, MN DEED, LCCMR, or GMRPTC. "
        "Lead with the youth access problem (70% quit sports by 13, cost is #1 barrier), "
        "describe the program and its reach, then quantify subsidy and economic impact. "
        "Close with connection to the region's long-term vitality. Grant-application ready."
    )
    sub = max(0, float(p.cost_per_participant) - float(p.participant_fee))
    prompt = (
        f"Program: {p.name}\n"
        f"Category: {p.category.value.replace('_', ' ')} | Sport: {p.sport or 'multi-sport'}\n"
        f"Ages: {p.target_age_min or 'all'}–{p.target_age_max or '+'}\n"
        f"Youth served: {p.youth_served} | Capacity: {p.capacity or 'open'} | Enrolled: {p.enrolled}\n"
        f"Participant fee: ${float(p.participant_fee):.0f} | True cost: ${float(p.cost_per_participant):.0f}\n"
        f"Subsidy per participant: ${sub:.0f} | Total subsidy deployed: ${sub * p.enrolled:.0f}\n"
        f"Description: {p.description}"
    )
    try:
        narrative = await _claude(system, prompt, max_tokens=500)
        return {"program_id": program_id, "program_name": p.name, "narrative": narrative.strip()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Routes — Foundation Card ──────────────────────────────────────────────────

@router.get("/foundation-card", response_model=FoundationCardStats)
async def foundation_card_stats(current_user: User = Depends(require_role(UserRole.STAFF))):
    """Foundation Card program KPIs. Revenue target: $416K/yr."""
    # Placeholder until Foundation Card member table is built
    return FoundationCardStats(
        individual_members=700,     # Year 1 target
        family_members=400,
        corporate_members=250,
        total_members=1350,
        monthly_revenue=33500,      # avg Year 1 monthly
        annual_run_rate=402_000,
        partner_count=25,           # Year 1: 25 → Year 3: 75+
        avg_member_savings=1425,    # $750-$2,100 range midpoint
        year3_target=4500,          # 4,500 members Year 3
    )


# ── Routes — NIL Program ──────────────────────────────────────────────────────

@router.post("/nil/{athlete_id}/profile")
async def generate_nil_profile(
    athlete_id: str,
    athlete_name: str = Query(...),
    sport: str = Query(...),
    school: str = Query(...),
    grade: str = Query(...),
    instagram: Optional[str] = Query(None),
    followers: Optional[int] = Query(None),
    highlights: Optional[str] = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
):
    """Claude generates an NIL athlete profile and media kit for LPF's NIL program."""
    system = (
        f"You are the NIL program coordinator for {LPF_CONTEXT} "
        "Create a professional NIL athlete media kit profile for a high school athlete. "
        "Include: athlete bio (2-3 sentences), social media brand summary, "
        "sponsorship value proposition (why local businesses should partner with this athlete), "
        "3 suggested local partnership categories, and a rate card suggestion. "
        "Tone: professional but accessible. This athlete deserves real opportunities. "
        "No JSON. Formatted as a media kit."
    )
    prompt = (
        f"Athlete: {athlete_name} | Sport: {sport} | School: {school} | Grade: {grade}\n"
        f"Instagram: {instagram or 'TBD'} | Followers: {followers or 'Growing'}\n"
        f"Highlights / achievements: {highlights or 'Strong competitor, community-involved athlete'}"
    )
    try:
        profile = await _claude(system, prompt, max_tokens=600)
        return {
            "athlete_id": athlete_id,
            "athlete_name": athlete_name,
            "sport": sport,
            "school": school,
            "media_kit": profile.strip(),
            "generated_at": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Routes — Donors ───────────────────────────────────────────────────────────

@router.get("/donors/at-risk", response_model=list[DonorResponse])
async def at_risk_donors(
    threshold: float = Query(0.60),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    r = await db.execute(
        select(FoundationDonor).where(and_(FoundationDonor.is_active == True, FoundationDonor.churn_risk >= threshold))
        .order_by(FoundationDonor.churn_risk.desc())
    )
    return [await _to_donor_response(d, db) for d in r.scalars().all()]


@router.get("/donors", response_model=list[DonorResponse])
async def list_donors(
    tier: Optional[DonorTier] = Query(None),
    limit: int = Query(100),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(FoundationDonor).where(FoundationDonor.is_active == True)
    if tier:
        query = query.where(FoundationDonor.tier == tier)
    result = await db.execute(query.order_by(FoundationDonor.total_given.desc()).limit(limit))
    return [await _to_donor_response(d, db) for d in result.scalars().all()]


@router.post("/donors", response_model=DonorResponse, status_code=status.HTTP_201_CREATED)
async def add_donor(
    req: DonorCreate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    d = FoundationDonor(id=str(uuid.uuid4()), tier=DonorTier.FRIEND, total_given=Decimal("0"), is_active=True, **req.model_dump())
    db.add(d)
    await db.flush()
    return await _to_donor_response(d, db)


@router.get("/donors/{donor_id}", response_model=DonorResponse)
async def get_donor(donor_id: str, current_user: User = Depends(require_role(UserRole.STAFF)), db: AsyncSession = Depends(get_db)):
    d = await db.get(FoundationDonor, donor_id)
    if not d:
        raise HTTPException(status_code=404, detail="Donor not found")
    return await _to_donor_response(d, db)


@router.patch("/donors/{donor_id}", response_model=DonorResponse)
async def update_donor(donor_id: str, req: DonorUpdate, current_user: User = Depends(require_role(UserRole.STAFF)), db: AsyncSession = Depends(get_db)):
    d = await db.get(FoundationDonor, donor_id)
    if not d:
        raise HTTPException(status_code=404, detail="Donor not found")
    for k, v in req.model_dump(exclude_none=True).items():
        setattr(d, k, v)
    await db.flush()
    return await _to_donor_response(d, db)


@router.post("/donors/{donor_id}/gift", response_model=DonorResponse)
async def log_gift(donor_id: str, req: GiftCreate, current_user: User = Depends(require_role(UserRole.STAFF)), db: AsyncSession = Depends(get_db)):
    d = await db.get(FoundationDonor, donor_id)
    if not d:
        raise HTTPException(status_code=404, detail="Donor not found")
    gift = DonorContribution(
        id=str(uuid.uuid4()), donor_id=donor_id, amount=req.amount,
        gift_date=req.gift_date, campaign=req.campaign, designation=req.designation,
        payment_method=req.payment_method, is_recurring=req.is_recurring, notes=req.notes,
    )
    db.add(gift)
    d.total_given = (d.total_given or Decimal("0")) + req.amount
    d.last_gift_date = req.gift_date
    if not d.first_gift_date:
        d.first_gift_date = req.gift_date
    if req.is_recurring:
        d.is_recurring = True
    d.tier = _donor_tier(float(d.total_given))
    await db.flush()
    return await _to_donor_response(d, db)


@router.post("/donors/{donor_id}/letter")
async def donor_stewardship_letter(
    donor_id: str,
    letter_type: str = Query("thank_you", regex="^(thank_you|impact_report|renewal_ask|major_gift|corporate_sponsor)$"),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Claude writes an LPF-branded stewardship letter."""
    d = await db.get(FoundationDonor, donor_id)
    if not d:
        raise HTTPException(status_code=404, detail="Donor not found")
    gift_r = await db.execute(
        select(DonorContribution).where(DonorContribution.donor_id == donor_id)
        .order_by(DonorContribution.gift_date.desc()).limit(1)
    )
    last_gift = gift_r.scalar_one_or_none()

    INSTRUCTIONS = {
        "thank_you":        ("Warm, specific thank-you for a recent gift. Reference the exact amount and what it funds. Include one concrete impact stat. Close with mission line.", 400),
        "impact_report":    ("Show this donor how their cumulative giving has changed lives. Use specific program examples. Include youth served numbers. Invite them to visit NXS.", 600),
        "renewal_ask":      ("Warm renewal appeal for a lapsed donor. Not pushy. Reference their history. Mention one new LPF program milestone. End with easy giving option.", 450),
        "major_gift":       ("Major gift stewardship for a top-tier donor. Reference naming opportunity for the Replay Store, scholarship fund, or Skill Shot Academy space. Invite to exclusive tour.", 500),
        "corporate_sponsor":("Corporate sponsor thank-you. Reference CSR impact, employee engagement opportunities, Foundation Card partnership, and logo placement. Include ROI data.", 500),
    }
    instr, max_tok = INSTRUCTIONS[letter_type]
    system = (
        f"You are Shaun Marline, Executive Director of the Level Playing Field Foundation, Proctor MN. "
        f"{instr} Sign as: Shaun Marline, Executive Director, Level Playing Field Foundation | "
        f"#TimeToLevelUP | levelplayingfieldfoundation.org. Proper letter format. No JSON."
    )
    name = d.recognition_name or d.name
    last_gift_line = f"Most recent gift: ${float(last_gift.amount):,.0f} on {last_gift.gift_date} ({last_gift.designation or 'general support'})\n" if last_gift else "First-time donor\n"
    prompt = (
        f"Donor: {name} ({d.donor_type}) | Tier: {d.tier.value}\n"
        f"Total given: ${float(d.total_given or 0):,.0f} | Is recurring: {d.is_recurring}\n"
        + last_gift_line +
        f"Days since last gift: {_days_since(d.last_gift_date) or '—'}\n"
        f"Giving interests: {d.giving_interests or 'general support'}\n"
        f"LPF 5-yr target: $34.2M revenue, 20,000+ youth served, 38,000+ equipment pieces distributed"
    )
    try:
        letter = await _claude(system, prompt, max_tokens=max_tok)
        return {"type": letter_type, "donor": name, "letter": letter.strip()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/donors/batch-risk", response_model=DonorRiskResult)
async def batch_donor_risk(current_user: User = Depends(require_role(UserRole.STAFF)), db: AsyncSession = Depends(get_db)):
    import time
    t0 = time.monotonic()
    r = await db.execute(select(FoundationDonor).where(FoundationDonor.is_active == True))
    donors = r.scalars().all()
    system = "You are a nonprofit donor retention AI. Score lapse risk 0.0-1.0. Return ONLY {\"risk\": 0.0-1.0}."
    scored = at_risk = lapsed = 0
    for i in range(0, len(donors), 5):
        batch = donors[i:i+5]
        tasks = [_claude(system, json.dumps({"days_since": _days_since(d.last_gift_date) or 999, "total_given": float(d.total_given or 0), "tier": d.tier.value, "recurring": d.is_recurring}), max_tokens=40) for d in batch]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for d, raw in zip(batch, results):
            scored += 1
            if isinstance(raw, Exception):
                continue
            try:
                risk = float(_parse_json(raw)["risk"])
                d.churn_risk = risk
                if risk >= 0.60: at_risk += 1
                if (_days_since(d.last_gift_date) or 0) >= 365: lapsed += 1
            except Exception:
                pass
    await db.flush()
    return DonorRiskResult(scored=scored, at_risk=at_risk, lapsed=lapsed, duration_ms=int((time.monotonic() - t0) * 1000))


# ── Routes — AI Reports ───────────────────────────────────────────────────────

@router.post("/report/impact")
async def impact_report(
    audience: str  = Query("grant_body", regex="^(grant_body|board|donors|public|irrrb|mn_deed)$"),
    start_date: date = Query(default_factory=lambda: date.today().replace(month=1, day=1)),
    end_date:   date = Query(default_factory=date.today),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    LPF impact report for specific audiences including IRRRB and MN DEED grant bodies.
    """
    progs_r = await db.execute(select(FoundationProgram).where(and_(
        FoundationProgram.start_date <= end_date, FoundationProgram.end_date >= start_date
    )))
    programs = progs_r.scalars().all()
    youth = sum(p.youth_served for p in programs)
    total_sub = sum(max(0, float(p.cost_per_participant) - float(p.participant_fee)) * p.enrolled for p in programs)
    aw_r = await db.execute(select(func.count(ScholarshipAward.id), func.sum(ScholarshipAward.amount_awarded)).where(ScholarshipAward.award_date.between(start_date, end_date)))
    sch_count, sch_value = aw_r.one()
    raised_r = await db.execute(select(func.sum(DonorContribution.amount)).where(DonorContribution.gift_date.between(start_date, end_date)))
    raised = float(raised_r.scalar() or 0)

    AUDIENCE_INSTRUCTIONS = {
        "grant_body":  "Write for a generic grant review committee. Formal, metric-rich, SMART outcomes. Headers: Executive Summary, Problem Statement, Program Impact, Financial Stewardship, Community Need, 5-Year Vision.",
        "irrrb":       f"Write specifically for the Iron Range Resources & Rehabilitation Board (IRRRB). Emphasize Iron Range economic development, job creation ({'{100+ jobs by Year 5}'}), tourism infrastructure, regional youth retention, and the NXS campus as a regional economic anchor. Reference Phase 2 Skill Shot Academy as a destination asset.",
        "mn_deed":     "Write specifically for MN DEED (Minnesota Department of Employment and Economic Development). Emphasize workforce development, community economic vitality, youth-to-workforce pipeline, job creation (100+ jobs), and the Foundation Card's local business ecosystem.",
        "board":       "Write for the LPF Board of Directors. Strategic, financial, governance-focused. Cover Phase 1 performance, Phase 2 readiness, program ratio (85%), and 3 board priorities.",
        "donors":      "Write for donors. Warm, story-driven. Lead with a child's experience in the Iron Range, show how their gift unlocked it. Close with Phase 2 vision and naming opportunities.",
        "public":      "Write for the community / social media. Energetic, proud, Iron Range voice. Show LPF as the heart of the region's youth sports ecosystem. Use #TimeToLevelUP.",
    }
    ctx = {
        "organization": "Level Playing Field Foundation (NXS Foundation Inc., 501c3)",
        "ed": "Shaun Marline, Executive Director",
        "location": "Proctor, MN (St. Louis County) — Iron Range / Duluth-Superior region",
        "period": f"{start_date} to {end_date}",
        "youth_served": youth, "programs_run": len(programs),
        "scholarships_awarded": sch_count or 0,
        "scholarship_value": round(float(sch_value or 0), 0),
        "subsidy_deployed": round(total_sub, 0),
        "donor_raised": round(raised, 0),
        "mission": "Every Kid. Every Sport. Every Opportunity.",
        "5yr_revenue_target": "34.2M", "5yr_youth_target": "20,000+",
        "5yr_equipment": "38,000+ pieces", "jobs_created": "100+ by Year 5",
        "phase2": "Skill Shot Academy — $4.65M investment, Year 3 launch, $3.8M Year 1 revenue",
        "puttview": "Exclusive PuttView AR installation within 200 miles — 137% ROI",
        "program_service_ratio": "85% (IRS best practice)",
    }
    system = (
        f"You are Shaun Marline, Executive Director of {LPF_CONTEXT} "
        f"{AUDIENCE_INSTRUCTIONS[audience]} "
        "Write 4-6 paragraphs. Specific with data. Reference 70% youth dropout statistic. No JSON."
    )
    try:
        report = await _claude(system, json.dumps(ctx), max_tokens=1500)
        return {"period": f"{start_date} – {end_date}", "audience": audience, "report": report.strip(), "data": ctx, "generated_at": datetime.utcnow().isoformat()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/report/grant-alignment")
async def grant_alignment_report(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Maps LPF programs to open grants (IRRRB, MN DEED, LCCMR, GMRPTC + others)."""
    progs_r  = await db.execute(select(FoundationProgram).where(FoundationProgram.is_active == True))
    programs = progs_r.scalars().all()
    grants_r = await db.execute(select(Grant))
    grants   = grants_r.scalars().all()
    open_grants = [g for g in grants if g.status not in (GrantStatus.AWARDED, GrantStatus.DECLINED)]

    prog_summary = [{"name": p.name, "category": p.category.value, "sport": p.sport, "youth_served": p.youth_served} for p in programs]
    funder_context = "\n".join([f"- {funder}: {desc}" for funder, desc in LPF_GRANT_FUNDERS.items()])

    system = (
        f"You are the grant strategy AI for {LPF_CONTEXT} "
        "Match Foundation programs to open grants and known regional funders. "
        "Return ONLY valid JSON: list of alignment objects with keys: "
        "grant_name, funder, match_score (0.0-1.0), programs_aligned (list), "
        "narrative_hook (1 sentence), action ('apply now'/'prepare'/'already funded'). "
        "Include 5-8 strongest. No preamble."
    )
    prompt = (
        f"Active LPF programs: {json.dumps(prog_summary)}\n\n"
        f"Key regional/national funders and their priorities:\n{funder_context}\n\n"
        f"Open tracked grants: {json.dumps([{'name': g.name, 'funder': g.funder, 'amount': float(g.amount_requested or 0), 'status': g.status.value} for g in open_grants[:10]])}"
    )
    try:
        raw = await _claude(system, prompt, max_tokens=1000)
        items = _parse_json(raw)
        return {"alignments": items, "generated_at": datetime.utcnow().isoformat()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/grant-proposal/{funder}")
async def grant_proposal_section(
    funder: str,
    section: str = Query("full", regex="^(full|executive_summary|problem_statement|program_narrative|budget_narrative|evaluation)$"),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Claude writes a specific grant proposal section targeted to a specific funder.
    Funders: IRRRB, MN_DEED, LCCMR, GMRPTC, Community_Foundation, Otto_Bremer
    """
    funder_key = funder.replace("_", " ").upper()
    funder_desc = LPF_GRANT_FUNDERS.get(funder.replace("_", " "), f"Regional funder — {funder}")

    progs_r = await db.execute(select(FoundationProgram).where(FoundationProgram.is_active == True))
    programs = progs_r.scalars().all()
    youth = sum(p.youth_served for p in programs)

    SECTION_INSTRUCTIONS = {
        "executive_summary": "Write a 1-page executive summary (250-300 words). Lead with the problem, solution, and impact numbers. End with funding ask.",
        "problem_statement":  "Write a 2-paragraph problem statement. Lead with the 70% youth dropout statistic, cost barriers ($1,000-$3,500/yr/child), and the Iron Range's lack of comparable equity organizations within 60 miles.",
        "program_narrative":  "Write a 3-paragraph program narrative covering the 5 integrated programs, Phase 1 operations, and Phase 2 Skill Shot Academy. Be specific about capacity, reach, and subsidy.",
        "budget_narrative":   "Write a budget narrative explaining Phase 1 ($1.847M) and Phase 2 ($4.65M) financing. Explain 85% program service ratio, diversified revenue streams, and how grant funds will be deployed.",
        "evaluation":         "Write an evaluation plan section. Include SMART outcomes: youth served (2,000 Yr1 → 20,000 Yr5), equipment pieces (5,000 → 38,000), scholarships (500+/yr), Foundation Card members (1,350 → 4,500), jobs created (35 → 100+).",
        "full":               "Write a complete grant proposal with all sections: Executive Summary, Organization Background, Problem Statement, Program Narrative, Evaluation Plan, Budget Narrative, and Conclusion.",
    }

    system = (
        f"You are the grant writer for {LPF_CONTEXT} "
        f"You are writing a grant proposal to {funder_key}: {funder_desc}. "
        f"{SECTION_INSTRUCTIONS[section]} "
        "Reference actual data. Be persuasive and mission-aligned. No JSON."
    )
    prompt = (
        f"Funder: {funder_key}\nSection: {section}\n"
        f"Youth served YTD: {youth}\nActive programs: {len(programs)}\n"
        f"Phase 1 annual revenue: $1,847,000 | Phase 2 investment: $4,650,000\n"
        f"5-year combined revenue: $34.2M | 5-year net income: $11.5M\n"
        f"PuttView AR: exclusive within 200 miles — 137% ROI, $153K/yr\n"
        f"Sports served: Flag football, soccer, lacrosse, volleyball, softball, basketball, pickleball, robotics"
    )
    try:
        proposal = await _claude(system, prompt, max_tokens=2000)
        return {"funder": funder, "section": section, "proposal": proposal.strip(), "generated_at": datetime.utcnow().isoformat()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/story/{app_id}")
async def recipient_story(
    app_id: str,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Claude writes a compelling LPF recipient story for grant reports and donor newsletters."""
    app = await db.get(ScholarshipApplication, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    system = (
        f"You are the storyteller for {LPF_CONTEXT} "
        "Write a compelling 2-3 paragraph recipient story for a grant report or donor newsletter. "
        "Set the scene in the Iron Range / Duluth-Superior region. "
        "Lead with the youth's situation and the cost barrier they faced, "
        "then how the LPF scholarship or equipment changed their access, "
        "then a forward-looking close about their future. "
        "Write with warmth and dignity. Use first name only for privacy. No JSON."
    )
    prompt = (
        f"First name: {app.applicant_name.split()[0]}\n"
        f"Age: {app.applicant_age or '—'} | Sport: {app.sport}\n"
        f"School: {app.school or 'local school'} | Grade: {app.grade or '—'}\n"
        f"Type: {app.scholarship_type.value.replace('_', ' ')}\n"
        f"Essay: {(app.essay or 'A young athlete from the Iron Range who deserves the chance to play.')[:400]}"
    )
    try:
        story = await _claude(system, prompt, max_tokens=500)
        return {"application_id": app_id, "story": story.strip(), "generated_at": datetime.utcnow().isoformat()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/impact")
async def impact_metrics(
    start_date: date = Query(default_factory=lambda: date.today().replace(month=1, day=1)),
    end_date:   date = Query(default_factory=date.today),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    progs_r = await db.execute(select(FoundationProgram).where(and_(FoundationProgram.start_date <= end_date, FoundationProgram.end_date >= start_date)))
    programs = progs_r.scalars().all()
    youth = sum(p.youth_served for p in programs)
    total_sub = sum(max(0, float(p.cost_per_participant) - float(p.participant_fee)) * p.enrolled for p in programs)
    aw_r = await db.execute(select(func.count(ScholarshipAward.id), func.sum(ScholarshipAward.amount_awarded)).where(ScholarshipAward.award_date.between(start_date, end_date)))
    sch_count, sch_value = aw_r.one()
    raised_r = await db.execute(select(func.sum(DonorContribution.amount)).where(DonorContribution.gift_date.between(start_date, end_date)))
    raised = float(raised_r.scalar() or 0)
    grants_r = await db.execute(select(func.sum(Grant.amount_awarded)).where(and_(Grant.status == GrantStatus.AWARDED, Grant.deadline.between(start_date, end_date))))
    grant_income = float(grants_r.scalar() or 0)
    total_income = raised + grant_income
    return {
        "period": f"{start_date} – {end_date}",
        "youth_served": youth,
        "programs_run": len(programs),
        "unique_sports": len(set(p.sport for p in programs if p.sport)),
        "scholarship_awards": sch_count or 0,
        "scholarship_value": round(float(sch_value or 0), 2),
        "subsidy_deployed": round(total_sub, 2),
        "avg_subsidy_per_youth": round(total_sub / max(youth, 1), 2),
        "donor_raised": round(raised, 2),
        "grant_income": round(grant_income, 2),
        "donor_funded_pct": round(raised / max(total_income, 1) * 100, 1),
        "grant_funded_pct": round(grant_income / max(total_income, 1) * 100, 1),
        "program_service_ratio": 0.85,
        "five_year_targets": FIVE_YEAR_TARGETS,
        "phase1_monthly_model": PHASE1_MONTHLY_TARGETS,
        "phase2_monthly_model": PHASE2_MONTHLY,
    }


@router.post("/equity-analysis")
async def equity_analysis(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    progs_r = await db.execute(select(FoundationProgram).where(FoundationProgram.is_active == True))
    programs = progs_r.scalars().all()
    apps_r  = await db.execute(select(ScholarshipApplication))
    apps    = apps_r.scalars().all()
    from collections import Counter
    sport_c = Counter(a.sport for a in apps)
    age_dist = [a.applicant_age for a in apps if a.applicant_age]
    free_lunch_pct = round(sum(1 for a in apps if a.free_lunch) / len(apps) * 100, 1) if apps else 0
    ctx = {
        "active_programs": len(programs),
        "youth_served": sum(p.youth_served for p in programs),
        "sports_covered": list(set(p.sport for p in programs if p.sport)),
        "total_subsidy": sum(max(0, float(p.cost_per_participant)-float(p.participant_fee))*p.enrolled for p in programs),
        "scholarship_apps_by_sport": dict(sport_c.most_common(8)),
        "avg_applicant_age": round(sum(age_dist)/len(age_dist), 1) if age_dist else None,
        "free_lunch_qualifier_pct": free_lunch_pct,
        "adaptive_programs": sum(1 for p in programs if p.category == ProgramCategory.ADAPTIVE_SPORTS),
        "youth_dropout_problem": "70% of youth quit sports by age 13 — cost is #1 barrier",
        "regional_gap": "No comparable organization within 60 miles",
        "lpf_target_sports": ["flag football","soccer","lacrosse","volleyball","softball","basketball","pickleball","robotics"],
    }
    system = (
        f"You are the equity analyst for {LPF_CONTEXT} "
        "Analyze program reach and identify gaps. Return ONLY valid JSON: "
        '{"equity_score": 0.0-1.0, "strengths": ["string"], "gaps": ["string"], '
        '"recommendations": ["string"], "narrative": "2-3 paragraph equity analysis", '
        '"grant_talking_points": ["string — specific to IRRRB/DEED/LCCMR audiences"]}. No preamble.'
    )
    try:
        raw = await _claude(system, json.dumps(ctx), max_tokens=800)
        data = _parse_json(raw)
        return {**data, "data_inputs": ctx, "generated_at": datetime.utcnow().isoformat()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
