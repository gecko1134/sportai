"""
NXS Organizational Structure & Business Plan AI

Intelligence layer spanning all four entities in the NXS / Nexus Domes ecosystem.
Claude synthesizes cross-entity data to produce business plans, strategic plans,
investor narratives, development pipeline reports, and org-wide KPI dashboards.

─────────────────────────────────────────────────────────────────────────────
FOUR ENTITIES

  1. NEXUS DOMES INC.                     (For-profit LLC)
     Parent operating company. Employs staff, holds facility leases,
     operates NXS National Complex day-to-day. Revenue: tournaments,
     memberships, rentals, F&B, healthcare lease (TCO $31,250/mo fixed),
     camps & leagues, sponsorships. Phase 1 target: $1,847,000/yr.

  2. NXS NATIONAL COMPLEX                (Operations Division of Nexus Domes)
     704 Kirkus Street, Proctor MN 55810 | ISG Project #24688001
     Physical campus: Large Dome 171,700 sqft, Smaller Dome 36,100 sqft,
     Health Center 15,700 sqft, 2 outdoor soccer fields (195'×330' each),
     Rink 1 ice (200'×85'), campground, 85-unit hotel, 40-unit apartments,
     1,656 parking stalls. Trail connections: Superior Hiking Trail,
     Willard Munger State Trail, Carlton County snowmobile corridor.

  3. NXS FOUNDATION INC. / LPF           (501(c)(3) Nonprofit)
     Level Playing Field Foundation. ED: Shaun Marline.
     Mission: Every Kid. Every Sport. Every Opportunity. #TimeToLevelUP
     Programs: Equipment Exchange, Scholarships, NIL, Replay Store,
     Foundation Card. Grant targets: IRRRB, MN DEED, LCCMR, GMRPTC.
     Phase 1 charitable revenue: $1,847,000/yr integrated.

  4. NGP DEVELOPMENT                      (Real Estate & Development Entity)
     Capital development arm. Responsible for:
       Phase 1 Campus: $5,200,000 (community bonds, grants, bank financing)
       Phase 2 Skill Shot Academy: $4,650,000 (SBA 504 $2M, naming rights
         $1M, state grants $750K, crowdfunding $900K) — Year 3 launch.
       Hotel (85 units), Apartments (40 units), Campground
       Future: Phase 3 residential / mixed-use, additional dome capacity.
     Total capital pipeline: $9,850,000 across all phases.
     Engineering partner: ISG Engineering (Project #24688001)

─────────────────────────────────────────────────────────────────────────────
ENDPOINTS
  GET  /api/org/entities                    → all 4 entity records + KPIs
  POST /api/org/entities/seed               → seed canonical entity records
  GET  /api/org/entities/{type}             → single entity detail
  PATCH /api/org/entities/{type}            → update entity record
  GET  /api/org/structure                   → org chart data (hierarchy + relationships)

  GET  /api/org/business-plans              → all business plan sections
  GET  /api/org/business-plans/{entity}     → entity-specific plan sections
  POST /api/org/business-plans/{entity}/{section} → Claude writes/rewrites a section
  PATCH /api/org/business-plans/{id}        → update section content / approval
  DELETE /api/org/business-plans/{id}       → remove section

  GET  /api/org/initiatives                 → strategic initiative tracker
  POST /api/org/initiatives                 → create initiative
  PATCH /api/org/initiatives/{id}           → update progress
  POST /api/org/initiatives/{id}/ai-brief   → Claude initiative status brief

  GET  /api/org/development                 → NGP development project pipeline
  POST /api/org/development                 → add development project
  POST /api/org/development/seed            → seed canonical NGP projects
  PATCH /api/org/development/{id}           → update project
  POST /api/org/development/{id}/report     → Claude project status report

  GET  /api/org/kpi-dashboard               → cross-entity KPI dashboard
  POST /api/org/report/entity/{type}        → Claude entity-specific report
  POST /api/org/report/consolidated         → Claude full consolidated report
  POST /api/org/report/investor             → Claude investor deck narrative
  POST /api/org/report/grant-deck           → Claude grant deck (IRRRB/DEED focus)
  POST /api/org/strategic-plan              → Claude 5-year strategic plan
  POST /api/org/swot/{entity}               → Claude SWOT analysis per entity
  POST /api/org/org-memo                    → Claude inter-entity governance memo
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

from core.database import get_db
from core.auth import require_role, get_current_user
from core.config import settings
from models.user import User, UserRole
from models.domain import (
    OrganizationalEntity, LegalEntity, EntityStage,
    BusinessPlan, BusinessPlanSection,
    StrategicInitiative, InitiativeStatus, InitiativePriority,
    DevelopmentProject, DevelopmentPhase, DevelopmentProjectStatus,
    # Operational data cross-references
    RevenueRecord, Booking, BookingStatus,
    Member, MEMBERSHIP_RATES,
    Grant, GrantStatus,
    Event, Tournament,
    ScholarshipAward,
)

router = APIRouter()
claude_client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

# ── Master Context ─────────────────────────────────────────────────────────────

NXS_ECOSYSTEM = """
NXS Ecosystem — Proctor, Minnesota (Iron Range / Duluth-Superior Region)
Leadership: Shaun Marline, Executive Director | shaun.marline@gmail.com
Campus: 704 Kirkus Street, Proctor MN 55810 | ISG Engineering #24688001

ENTITY 1 — NEXUS DOMES INC. (For-profit LLC, primary operating company)
  Operations: NXS National Complex — multi-sport indoor/outdoor campus
  Revenue streams: Tournaments ($125K-$275K/mo), Memberships ($12.5K/mo recurring),
    Facility rentals ($35K-$65K/mo), Camps & leagues ($5K-$50K/mo),
    Sponsorships ($25K/mo), Healthcare Lease / Twin Cities Orthopedics ($31,250/mo fixed),
    Food & Beverage ($8K-$20K/mo)
  Phase 1 annual target: $1,847,000
  5-year Phase 1 revenue: $13,744,635 (20% annual growth)

ENTITY 2 — NXS NATIONAL COMPLEX (Facility operations, division of Nexus Domes)
  Campus specs: Large Dome 171,700 sqft (294'×584' turf), Smaller Dome 36,100 sqft,
    Health Center 15,700 sqft, 2 outdoor soccer fields 195'×330', Rink 1 200'×85' ice,
    85-unit hotel, 40-unit apartments, campground, 1,656 parking stalls
  Trail connections: Superior Hiking Trail, Willard Munger State Trail,
    Carlton County snowmobile corridor
  Technology: SportsKey (programs), OneCause (fundraising), WooCommerce (e-commerce),
    QuickBooks (accounting), Stripe (payments), TrackMan + PuttView AR (Phase 2)

ENTITY 3 — NXS FOUNDATION INC. / LEVEL PLAYING FIELD FOUNDATION (501c3 nonprofit)
  Mission: "Every Kid. Every Sport. Every Opportunity." #TimeToLevelUP
  Website: levelplayingfieldfoundation.org
  5 Programs: Equipment Exchange, Scholarships, NIL, Replay Sports Store, Foundation Card
  8 Sports: flag football, soccer, lacrosse, volleyball, softball, basketball, pickleball, robotics
  Problem solved: 70% of youth quit sports by 13 — cost is #1 barrier; no comparable
    org within 60 miles of the Iron Range
  Grant targets: IRRRB, MN DEED, LCCMR, GMRPTC + national foundations
  Foundation Card: $416K/yr target (1,350 → 4,500 members Year 1 → Year 3)
  5-year impact targets: 20,000+ youth served, 38,000+ equipment pieces, 100+ jobs

ENTITY 4 — NGP DEVELOPMENT (Real estate & facility development entity)
  Capital pipeline: Phase 1 $5,200,000 (complete/ongoing) + Phase 2 $4,650,000 (Year 3)
  Phase 2 — Skill Shot Academy: 46,600 sqft premium entertainment destination
    PuttView AR: EXCLUSIVE within 200 miles | $280K investment | 137% ROI | $153K/yr
    Golf Simulators (TrackMan, 10 bays): $720K/yr
    Pickleball (10 courts): $594K/yr | Multi-Sport Pods (4): $494K/yr
    Restaurant & Bar: $919K/yr | Esports/VR: $202K/yr
    Phase 2 Year 1 revenue: $3,803,004
  Hotel: 85 units | Apartments: 40 units | Campground
  Phase 2 financing: SBA 504 $2M + Naming Rights $1M + State Grants $750K + Crowdfunding $900K
  Engineering partner: ISG Engineering (Project #24688001)
  Total 5-year capital: $9,850,000

CONSOLIDATED 5-YEAR PROJECTIONS (Business Plan 2025-2030):
  Combined revenue: $34.2M | Net income: $11.5M
  IRR: 36.8% | Payback period: 3.1 years | Program service ratio: 85%
  Youth served annually by Year 5: 20,000+ | Equipment pieces (5-yr): 38,000+
  Jobs created: 35 (Year 1) → 100+ (Year 5)
"""

ENTITY_DETAILS = {
    LegalEntity.NEXUS_DOMES: {
        "legal_name":  "Nexus Domes, Inc.",
        "dba":         "NXS National Complex",
        "entity_structure": "Limited Liability Company (LLC)",
        "address":     "704 Kirkus Street, Proctor MN 55810",
        "stage":       EntityStage.OPERATIONAL,
        "mission":     "Operate a world-class multi-sport facility that drives regional economic development, athletic excellence, and community health.",
        "vision":      "Become the premier sports and entertainment destination in the Upper Midwest, anchoring the Iron Range's economic revitalization.",
        "website":     "nxsnationalcomplex.com",
        "primary_contact": "Shaun Marline",
        "primary_email":   "shaun.marline@gmail.com",
        "annual_revenue":  Decimal("1847000"),
        "headcount":   35,
        "description": "For-profit LLC operating NXS National Complex — 171,700 sqft indoor turf dome, 36,100 sqft hardcourt dome, health center, outdoor fields, hotel, and apartments. Primary revenue entity in the NXS ecosystem.",
    },
    LegalEntity.NXS_COMPLEX: {
        "legal_name":  "NXS National Complex",
        "dba":         "NXS National Complex — ISG Project #24688001",
        "entity_structure": "Operational Division",
        "address":     "704 Kirkus Street, Proctor MN 55810 (St. Louis County)",
        "stage":       EntityStage.OPERATIONAL,
        "mission":     "Provide world-class sports and recreation infrastructure for the Iron Range and Duluth-Superior region.",
        "vision":      "The definitive multi-sport hub of the Upper Midwest — connecting athletes, communities, and economic opportunity.",
        "website":     "nxsnationalcomplex.com",
        "primary_contact": "Shaun Marline",
        "primary_email":   "shaun.marline@gmail.com",
        "total_assets":    Decimal("9850000"),
        "description": "Physical campus: 171,700 sqft turf dome, 36,100 sqft hardcourt, health center 15,700 sqft, 2 outdoor soccer fields, ice rink, 85-unit hotel, 40-unit apartments, campground, 1,656 parking stalls. Connected to Superior Hiking Trail, Willard Munger State Trail, and Carlton County snowmobile corridor.",
    },
    LegalEntity.LPF_FOUNDATION: {
        "legal_name":  "NXS Foundation Inc.",
        "dba":         "Level Playing Field Foundation",
        "entity_structure": "501(c)(3) Nonprofit Corporation",
        "address":     "704 Kirkus Street, Proctor MN 55810 (St. Louis County)",
        "stage":       EntityStage.OPERATIONAL,
        "mission":     "Every Kid. Every Sport. Every Opportunity. — Removing every financial barrier preventing youth from participating in sports, education, and community life.",
        "vision":      "A region where no child is left on the sidelines due to cost — serving as the national model for youth sports equity in rural and Iron Range communities.",
        "website":     "levelplayingfieldfoundation.org",
        "primary_contact": "Shaun Marline, Executive Director",
        "primary_email":   "shaun.marline@gmail.com",
        "annual_revenue":  Decimal("1200000"),
        "headcount":   12,
        "description": "501(c)(3) nonprofit. 5 integrated programs: Equipment Exchange (3-tier, modeled on Good Sports $115M+ distributed), Comprehensive Scholarships, NIL Program (50+ HS athletes), NXS Replay Sports Store (social enterprise), Foundation Card ($416K/yr). Targets: IRRRB, MN DEED, LCCMR, GMRPTC. Board: 15-17 members, 7 committees.",
    },
    LegalEntity.NGP_DEV: {
        "legal_name":  "NGP Development",
        "dba":         "NGP Development — NXS Campus Development",
        "entity_structure": "Development Entity / LLC",
        "address":     "704 Kirkus Street, Proctor MN 55810",
        "stage":       EntityStage.EXPANSION,
        "mission":     "Design, finance, and deliver world-class sports and community facility infrastructure that enables the NXS ecosystem to serve the region for generations.",
        "vision":      "Complete the NXS campus vision — Skill Shot Academy, full residential build-out, and Phase 3 expansion — establishing the Iron Range as a national sports destination.",
        "website":     "nxsnationalcomplex.com",
        "primary_contact": "Shaun Marline",
        "primary_email":   "shaun.marline@gmail.com",
        "total_assets":    Decimal("5200000"),
        "description": "Capital development arm. Phase 1: $5.2M campus build (complete/ongoing). Phase 2: $4.65M Skill Shot Academy — 46,600 sqft premium entertainment (Year 3 launch, $3.8M Year 1 revenue). Phase 2 financing: SBA 504 $2M + naming rights $1M + state grants $750K + crowdfunding $900K. Engineering: ISG Engineering Project #24688001.",
    },
}

NGP_SEED_PROJECTS = [
    {
        "project_name": "Phase 1 — NXS National Complex Campus",
        "entity_type":  LegalEntity.NGP_DEV,
        "phase":        DevelopmentPhase.OPERATIONAL,
        "status":       DevelopmentProjectStatus.COMPLETE,
        "description":  "Original NXS National Complex campus development. Large Dome (171,700 sqft), Smaller Dome (36,100 sqft), Health Center (15,700 sqft), outdoor soccer fields, access roads, parking (1,656 stalls), utilities, and site infrastructure.",
        "sqft":         223500,
        "total_investment": Decimal("5200000"),
        "spent_to_date":    Decimal("5200000"),
        "projected_revenue":Decimal("1847000"),
        "expected_roi_pct": 35.2,
        "payback_years":    3.5,
        "engineer":    "ISG Engineering",
        "project_number": "ISG #24688001",
        "jobs_created":    35,
        "community_impact": "Primary sports infrastructure for Iron Range / Duluth-Superior region. Anchor for regional economic development.",
        "financing_sources": json.dumps({"community_bonds": 1500000, "grants": 800000, "bank_financing": 1900000, "naming_rights": 500000, "equity": 500000}),
    },
    {
        "project_name": "Phase 2 — Skill Shot Academy (46,600 sqft Premium Entertainment)",
        "entity_type":  LegalEntity.NGP_DEV,
        "phase":        DevelopmentPhase.DESIGN,
        "status":       DevelopmentProjectStatus.ACTIVE,
        "description":  "Premium multi-sport entertainment destination. Golf simulators (10 TrackMan bays), PuttView AR putting (EXCLUSIVE within 200 miles — $280K investment, 137% ROI), 10 pickleball courts, 4 multi-sport pods, restaurant & bar, Esports/VR gaming center. Year 3 launch target. Year 1 projected revenue: $3,803,004.",
        "sqft":         46600,
        "total_investment": Decimal("4650000"),
        "spent_to_date":    Decimal("0"),
        "projected_revenue":Decimal("3803004"),
        "expected_roi_pct": 38.4,
        "payback_years":    2.8,
        "engineer":    "ISG Engineering",
        "project_number": "ISG #24688001-P2",
        "jobs_created":    45,
        "community_impact": "Regional destination asset — PuttView AR exclusivity within 200 miles. Adds premium entertainment to the Iron Range, drives tourism revenue and year-round visitation.",
        "financing_sources": json.dumps({"sba_504_loan": 2000000, "naming_rights": 1000000, "state_federal_grants": 750000, "community_crowdfunding": 900000}),
    },
    {
        "project_name": "Hotel — 85-Unit NXS Hospitality",
        "entity_type":  LegalEntity.NGP_DEV,
        "phase":        DevelopmentPhase.OPERATIONAL,
        "status":       DevelopmentProjectStatus.COMPLETE,
        "description":  "85-unit hotel on NXS campus. Serves tournament teams, visiting athletes, and regional travelers. Integrated with NXS booking system.",
        "sqft":         68000,
        "total_investment": Decimal("6800000"),
        "spent_to_date":    Decimal("6800000"),
        "projected_revenue":Decimal("1200000"),
        "expected_roi_pct": 17.6,
        "payback_years":    5.7,
        "jobs_created":    12,
        "community_impact": "Solves Iron Range lodging gap for tournament teams and visitors. Eliminates travel time to Duluth hotels.",
    },
    {
        "project_name": "Apartments — 40-Unit Residential",
        "entity_type":  LegalEntity.NGP_DEV,
        "phase":        DevelopmentPhase.OPERATIONAL,
        "status":       DevelopmentProjectStatus.COMPLETE,
        "description":  "40-unit residential apartments on NXS campus. Long-term housing for staff, athletes, and regional workforce. Supports economic development mission.",
        "sqft":         36000,
        "total_investment": Decimal("3200000"),
        "spent_to_date":    Decimal("3200000"),
        "projected_revenue":Decimal("480000"),
        "expected_roi_pct": 15.0,
        "payback_years":    6.7,
        "jobs_created":    4,
        "community_impact": "Addresses Iron Range workforce housing shortage. Stable, long-term community asset.",
    },
    {
        "project_name": "NXS Replay Sports Store — Retail Buildout",
        "entity_type":  LegalEntity.LPF_FOUNDATION,
        "phase":        DevelopmentPhase.DESIGN,
        "status":       DevelopmentProjectStatus.ACTIVE,
        "description":  "5,000-10,000 sqft Replay Sports Store adjacent to NXS National Complex. Play It Again Sports + Goodwill hybrid model. All net profits fund LPF Foundation programs. New/used/consignment/rental equipment. WooCommerce e-commerce.",
        "sqft":         7500,
        "total_investment": Decimal("350000"),
        "spent_to_date":    Decimal("0"),
        "projected_revenue":Decimal("142000"),
        "expected_roi_pct": 40.6,
        "payback_years":    2.5,
        "jobs_created":    15,
        "community_impact": "15-20 paid positions for teens. Circular economy for sports equipment. Revenue entirely funds youth scholarships and programs.",
    },
    {
        "project_name": "Phase 3 — Mixed-Use Expansion & Additional Dome Capacity",
        "entity_type":  LegalEntity.NGP_DEV,
        "phase":        DevelopmentPhase.FEASIBILITY,
        "status":       DevelopmentProjectStatus.PIPELINE,
        "description":  "Phase 3 long-term development: potential additional dome structure, mixed-use retail / restaurant / community spaces, and extended residential capacity. Feasibility study to commence post-Phase 2 stabilization. National franchise model exploration.",
        "sqft":         None,
        "total_investment": Decimal("8000000"),
        "spent_to_date":    Decimal("0"),
        "projected_revenue":Decimal("2500000"),
        "expected_roi_pct": 31.3,
        "payback_years":    3.2,
        "jobs_created":    25,
        "community_impact": "Long-term campus expansion — potential regional franchise model ($500K-$2M licensing revenue per location).",
    },
]

STRATEGIC_SEEDS = [
    {"title": "Phase 2 Capital Campaign — $4.65M Skill Shot Academy",
     "owner_entity": LegalEntity.NGP_DEV, "entities_involved": "nexus_domes_inc,lpf_foundation_inc",
     "status": InitiativeStatus.ACTIVE, "priority": InitiativePriority.CRITICAL,
     "budget_required": Decimal("4650000"), "progress_pct": 15,
     "kpi_target": "Close $4.65M by Q4 Year 2. SBA 504 commitment, $1M naming rights partner, $750K grant award",
     "description": "Secure full Phase 2 financing for Skill Shot Academy. Parallel tracks: SBA 504 loan application, anchor naming rights corporate partner, IRRRB/DEED state grants, community crowdfunding campaign.",
     "target_date": date.today() + timedelta(days=365)},
    {"title": "Foundation Card — 1,350 Member Year 1 Target",
     "owner_entity": LegalEntity.LPF_FOUNDATION, "entities_involved": "nexus_domes_inc",
     "status": InitiativeStatus.ACTIVE, "priority": InitiativePriority.HIGH,
     "budget_required": Decimal("50000"), "progress_pct": 30,
     "kpi_target": "1,350 members by Year 1 end ($402K revenue), 25 partner businesses",
     "description": "Launch Foundation Card community discount program. Recruit 25 initial business partners. Drive individual, family, and corporate memberships.",
     "target_date": date.today() + timedelta(days=180)},
    {"title": "IRRRB & MN DEED Grant Awards — $750K Target",
     "owner_entity": LegalEntity.LPF_FOUNDATION, "entities_involved": "ngp_development",
     "status": InitiativeStatus.ACTIVE, "priority": InitiativePriority.CRITICAL,
     "budget_required": Decimal("0"), "progress_pct": 40,
     "kpi_target": "$750K in IRRRB/MN DEED awards. Applications submitted Q1 2026",
     "description": "Secure Phase 2 state grant funding from Iron Range Resources & Rehabilitation Board (IRRRB) and MN DEED. Targets: economic development funds, youth sports infrastructure, Iron Range job creation.",
     "target_date": date.today() + timedelta(days=270)},
    {"title": "Replay Sports Store Launch",
     "owner_entity": LegalEntity.LPF_FOUNDATION, "entities_involved": "nexus_domes_inc,ngp_development",
     "status": InitiativeStatus.PLANNING, "priority": InitiativePriority.HIGH,
     "budget_required": Decimal("350000"), "progress_pct": 20,
     "kpi_target": "$142K net profit Year 1. 15-20 teen employment positions. 100+ drop-box locations.",
     "description": "Build out and launch NXS Replay Sports Store. Establish manufacturer partnerships (Nike, Under Armour, Wilson, Rawlings). Install 100+ equipment donation drop-boxes across Duluth-Superior region.",
     "target_date": date.today() + timedelta(days=365)},
    {"title": "PuttView AR Exclusive Agreement — Sign & Secure",
     "owner_entity": LegalEntity.NGP_DEV, "entities_involved": "nexus_domes_inc",
     "status": InitiativeStatus.PLANNING, "priority": InitiativePriority.HIGH,
     "budget_required": Decimal("280000"), "progress_pct": 0,
     "kpi_target": "Signed exclusive regional license — only PuttView AR within 200 miles",
     "description": "Execute exclusive PuttView AR regional license agreement. $280K investment yields 137% ROI ($153K/yr). Nearest competitor in Twin Cities (150 miles). Locks in competitive differentiation for Skill Shot Academy.",
     "target_date": date.today() + timedelta(days=270)},
    {"title": "Year 5 Scale — 20,000 Youth / 100 Jobs",
     "owner_entity": LegalEntity.LPF_FOUNDATION, "entities_involved": "nexus_domes_inc,ngp_development",
     "status": InitiativeStatus.IDENTIFIED, "priority": InitiativePriority.MEDIUM,
     "budget_required": Decimal("9850000"), "progress_pct": 15,
     "kpi_target": "20,000 youth served annually, 38,000 equipment pieces distributed, 100+ jobs created, $34.2M cumulative revenue",
     "description": "5-year consolidated mission target across all entities. Includes franchise model exploration ($500K-$2M/location), national equipment distribution, and technology platform licensing.",
     "target_date": date(date.today().year + 5, 12, 31)},
]

# ── Claude helper ─────────────────────────────────────────────────────────────

async def _claude(system: str, prompt: str, max_tokens: int = 2000) -> str:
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
        if clean.startswith("json"): clean = clean[4:]
    return json.loads(clean.strip())

# ── Schemas ───────────────────────────────────────────────────────────────────

class EntityUpdate(BaseModel):
    legal_name:       Optional[str]         = None
    stage:            Optional[EntityStage] = None
    headcount:        Optional[int]         = None
    annual_revenue:   Optional[Decimal]     = None
    total_assets:     Optional[Decimal]     = None
    description:      Optional[str]         = None
    mission:          Optional[str]         = None
    vision:           Optional[str]         = None
    notes:            Optional[str]         = None

class EntityResponse(BaseModel):
    id: str; entity_type: LegalEntity; legal_name: str; dba: Optional[str]
    entity_structure: Optional[str]; stage: EntityStage; address: Optional[str]
    description: Optional[str]; mission: Optional[str]; vision: Optional[str]
    headcount: Optional[int]; annual_revenue: Optional[float]
    total_assets: Optional[float]; website: Optional[str]
    primary_contact: Optional[str]; primary_email: Optional[str]
    model_config = {"from_attributes": True}

class BusinessPlanCreate(BaseModel):
    entity_type: LegalEntity
    section:     BusinessPlanSection
    title:       str = Field(..., min_length=1, max_length=255)
    content:     str
    notes:       Optional[str] = None

class BusinessPlanUpdate(BaseModel):
    title:         Optional[str]  = None
    content:       Optional[str]  = None
    is_approved:   Optional[bool] = None
    reviewer:      Optional[str]  = None
    last_reviewed: Optional[date] = None
    notes:         Optional[str]  = None

class BusinessPlanResponse(BaseModel):
    id: str; entity_type: LegalEntity; section: BusinessPlanSection
    version: int; title: str; content: str; ai_generated: bool
    word_count: Optional[int]; last_reviewed: Optional[date]
    reviewer: Optional[str]; is_approved: bool; created_at: datetime
    model_config = {"from_attributes": True}

class BPGenerateRequest(BaseModel):
    audience:   str = Field("investor", regex="^(investor|grant|board|bank|internal)$")
    tone:       str = Field("professional", regex="^(professional|formal|compelling|technical)$")
    word_count: int = Field(400, ge=150, le=1500)
    focus:      Optional[str] = None

class InitiativeCreate(BaseModel):
    title:             str              = Field(..., min_length=1, max_length=255)
    description:       Optional[str]   = None
    owner_entity:      LegalEntity
    entities_involved: Optional[str]   = None
    priority:          InitiativePriority = InitiativePriority.MEDIUM
    target_date:       Optional[date]  = None
    budget_required:   Optional[Decimal] = None
    kpi_target:        Optional[str]   = None

class InitiativeUpdate(BaseModel):
    status:         Optional[InitiativeStatus]  = None
    progress_pct:   Optional[int]               = None
    kpi_actual:     Optional[str]               = None
    budget_approved:Optional[Decimal]           = None
    completion_date:Optional[date]              = None
    notes:          Optional[str]               = None

class InitiativeResponse(BaseModel):
    id: str; title: str; description: Optional[str]; owner_entity: LegalEntity
    entities_involved: Optional[str]; status: InitiativeStatus
    priority: InitiativePriority; target_date: Optional[date]
    budget_required: Optional[float]; budget_approved: Optional[float]
    kpi_target: Optional[str]; kpi_actual: Optional[str]; progress_pct: int
    created_at: datetime
    model_config = {"from_attributes": True}

class DevProjectCreate(BaseModel):
    project_name:      str              = Field(..., min_length=1, max_length=255)
    entity_type:       LegalEntity      = LegalEntity.NGP_DEV
    phase:             DevelopmentPhase = DevelopmentPhase.FEASIBILITY
    description:       Optional[str]   = None
    sqft:              Optional[int]   = None
    total_investment:  Optional[Decimal] = None
    projected_revenue: Optional[Decimal] = None
    expected_roi_pct:  Optional[float] = None
    payback_years:     Optional[float] = None
    start_date:        Optional[date]  = None
    target_completion: Optional[date]  = None
    engineer:          Optional[str]   = None
    project_number:    Optional[str]   = None
    jobs_created:      Optional[int]   = None
    community_impact:  Optional[str]   = None
    financing_sources: Optional[str]   = None
    notes:             Optional[str]   = None

class DevProjectUpdate(BaseModel):
    phase:             Optional[DevelopmentPhase]          = None
    status:            Optional[DevelopmentProjectStatus]  = None
    spent_to_date:     Optional[Decimal]                   = None
    actual_completion: Optional[date]                      = None
    notes:             Optional[str]                       = None

class DevProjectResponse(BaseModel):
    id: str; project_name: str; entity_type: LegalEntity
    phase: DevelopmentPhase; status: DevelopmentProjectStatus
    description: Optional[str]; sqft: Optional[int]
    total_investment: Optional[float]; spent_to_date: Optional[float]
    projected_revenue: Optional[float]; expected_roi_pct: Optional[float]
    payback_years: Optional[float]; target_completion: Optional[date]
    engineer: Optional[str]; project_number: Optional[str]
    jobs_created: Optional[int]; spend_pct: float
    model_config = {"from_attributes": True}

class ConsolidatedReport(BaseModel):
    report_type:   str
    audience:      str
    generated_at:  datetime
    entities:      list[str]
    report:        str
    key_metrics:   dict

class SWOTAnalysis(BaseModel):
    entity_type:   LegalEntity
    strengths:     list[str]
    weaknesses:    list[str]
    opportunities: list[str]
    threats:       list[str]
    ai_narrative:  str
    generated_at:  datetime

# ── Helpers ───────────────────────────────────────────────────────────────────

def _to_dev_response(p: DevelopmentProject) -> DevProjectResponse:
    inv = float(p.total_investment or 0)
    spent = float(p.spent_to_date or 0)
    return DevProjectResponse(
        id=p.id, project_name=p.project_name, entity_type=p.entity_type,
        phase=p.phase, status=p.status, description=p.description, sqft=p.sqft,
        total_investment=float(p.total_investment) if p.total_investment else None,
        spent_to_date=float(p.spent_to_date) if p.spent_to_date else 0.0,
        projected_revenue=float(p.projected_revenue) if p.projected_revenue else None,
        expected_roi_pct=float(p.expected_roi_pct) if p.expected_roi_pct else None,
        payback_years=float(p.payback_years) if p.payback_years else None,
        target_completion=p.target_completion, engineer=p.engineer,
        project_number=p.project_number, jobs_created=p.jobs_created,
        spend_pct=round(spent / inv * 100, 1) if inv > 0 else 0.0,
    )

async def _pull_live_kpis(db: AsyncSession) -> dict:
    """Pull current operational KPIs across all entities for Claude context."""
    today      = date.today()
    year_start = today.replace(month=1, day=1)

    from models.domain import RevenueRecord, Booking, Member
    rev_r = await db.execute(select(func.coalesce(func.sum(RevenueRecord.amount), 0)).where(RevenueRecord.date >= year_start))
    bk_r  = await db.execute(select(func.count(Booking.id)).where(and_(Booking.booking_date >= year_start, Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.COMPLETED]))))
    mb_r  = await db.execute(select(func.count(Member.id)).where(Member.is_active == True))
    gr_r  = await db.execute(select(func.sum(Grant.amount_awarded)).where(and_(Grant.status == GrantStatus.AWARDED, Grant.deadline >= year_start)))
    sch_r = await db.execute(select(func.sum(ScholarshipAward.amount_awarded)).where(ScholarshipAward.award_date >= year_start))

    return {
        "revenue_ytd":     round(float(rev_r.scalar() or 0), 0),
        "bookings_ytd":    bk_r.scalar() or 0,
        "active_members":  mb_r.scalar() or 0,
        "grants_awarded_ytd": round(float(gr_r.scalar() or 0), 0),
        "scholarships_ytd":   round(float(sch_r.scalar() or 0), 0),
        "as_of":           today.isoformat(),
    }

# ── Routes — Entities ─────────────────────────────────────────────────────────

@router.post("/entities/seed", status_code=status.HTTP_201_CREATED)
async def seed_entities(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Seed the 4 canonical NXS ecosystem entities. Idempotent."""
    existing_r = await db.execute(select(OrganizationalEntity.entity_type))
    existing   = {r[0] for r in existing_r.all()}
    created = 0
    for entity_type, details in ENTITY_DETAILS.items():
        if entity_type in existing:
            continue
        e = OrganizationalEntity(
            id=str(uuid.uuid4()),
            entity_type=entity_type,
            is_active=True,
            **details,
        )
        db.add(e)
        created += 1
    await db.flush()
    return {"seeded": created, "total_entities": 4, "entities": [e.value for e in LegalEntity]}


@router.get("/entities", response_model=list[EntityResponse])
async def list_entities(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(OrganizationalEntity).where(OrganizationalEntity.is_active == True).order_by(OrganizationalEntity.entity_type))
    return [
        EntityResponse(
            id=e.id, entity_type=e.entity_type, legal_name=e.legal_name, dba=e.dba,
            entity_structure=e.entity_structure, stage=e.stage, address=e.address,
            description=e.description, mission=e.mission, vision=e.vision,
            headcount=e.headcount, annual_revenue=float(e.annual_revenue) if e.annual_revenue else None,
            total_assets=float(e.total_assets) if e.total_assets else None,
            website=e.website, primary_contact=e.primary_contact, primary_email=e.primary_email,
        )
        for e in result.scalars().all()
    ]


@router.get("/entities/{entity_type}", response_model=EntityResponse)
async def get_entity(
    entity_type: LegalEntity,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    r = await db.execute(select(OrganizationalEntity).where(OrganizationalEntity.entity_type == entity_type))
    e = r.scalar_one_or_none()
    if not e:
        raise HTTPException(status_code=404, detail="Entity not found — run /entities/seed first")
    return EntityResponse(
        id=e.id, entity_type=e.entity_type, legal_name=e.legal_name, dba=e.dba,
        entity_structure=e.entity_structure, stage=e.stage, address=e.address,
        description=e.description, mission=e.mission, vision=e.vision,
        headcount=e.headcount, annual_revenue=float(e.annual_revenue) if e.annual_revenue else None,
        total_assets=float(e.total_assets) if e.total_assets else None,
        website=e.website, primary_contact=e.primary_contact, primary_email=e.primary_email,
    )


@router.patch("/entities/{entity_type}", response_model=EntityResponse)
async def update_entity(
    entity_type: LegalEntity, req: EntityUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    r = await db.execute(select(OrganizationalEntity).where(OrganizationalEntity.entity_type == entity_type))
    e = r.scalar_one_or_none()
    if not e:
        raise HTTPException(status_code=404, detail="Entity not found")
    for k, v in req.model_dump(exclude_none=True).items():
        setattr(e, k, v)
    await db.flush()
    return EntityResponse(
        id=e.id, entity_type=e.entity_type, legal_name=e.legal_name, dba=e.dba,
        entity_structure=e.entity_structure, stage=e.stage, address=e.address,
        description=e.description, mission=e.mission, vision=e.vision,
        headcount=e.headcount, annual_revenue=float(e.annual_revenue) if e.annual_revenue else None,
        total_assets=float(e.total_assets) if e.total_assets else None,
        website=e.website, primary_contact=e.primary_contact, primary_email=e.primary_email,
    )


@router.get("/structure")
async def org_structure(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Org chart data — hierarchy, relationships, entity summaries."""
    inits_r = await db.execute(select(StrategicInitiative).where(StrategicInitiative.status == InitiativeStatus.ACTIVE))
    active_inits = inits_r.scalars().all()
    dev_r   = await db.execute(select(DevelopmentProject).where(DevelopmentProject.status.in_([DevelopmentProjectStatus.ACTIVE, DevelopmentProjectStatus.PIPELINE])))
    active_dev = dev_r.scalars().all()

    return {
        "hierarchy": {
            "root": {
                "name": "Shaun Marline — Founder & Executive Director",
                "title": "Founder / Executive Director",
                "location": "Proctor, MN",
                "email": "shaun.marline@gmail.com",
            },
            "entities": [
                {
                    "entity_type": "nexus_domes_inc",
                    "name": "Nexus Domes, Inc.",
                    "type": "For-Profit LLC",
                    "role": "Primary Operating Company",
                    "revenue": "$1,847,000/yr Phase 1",
                    "children": ["nxs_national_complex"],
                },
                {
                    "entity_type": "nxs_national_complex",
                    "name": "NXS National Complex",
                    "type": "Operations Division",
                    "parent": "nexus_domes_inc",
                    "role": "Facility Operations — 704 Kirkus St, Proctor MN",
                    "campus_sqft": 223500,
                },
                {
                    "entity_type": "lpf_foundation_inc",
                    "name": "NXS Foundation Inc. / Level Playing Field Foundation",
                    "type": "501(c)(3) Nonprofit",
                    "role": "Charitable arm — youth sports equity mission",
                    "mission": "Every Kid. Every Sport. Every Opportunity.",
                    "website": "levelplayingfieldfoundation.org",
                },
                {
                    "entity_type": "ngp_development",
                    "name": "NGP Development",
                    "type": "Development Entity / LLC",
                    "role": "Real estate & capital development",
                    "capital_pipeline": "$9,850,000 total",
                },
            ],
        },
        "relationships": [
            {"from": "nexus_domes_inc", "to": "nxs_national_complex", "type": "owns_operates", "label": "Operates"},
            {"from": "nexus_domes_inc", "to": "lpf_foundation_inc",   "type": "funds_programs","label": "Commercial revenue cross-subsidizes charitable programs"},
            {"from": "nexus_domes_inc", "to": "ngp_development",      "type": "client",         "label": "Capital projects client"},
            {"from": "ngp_development", "to": "nxs_national_complex",  "type": "developed",      "label": "Designed & built Phase 1 campus"},
            {"from": "ngp_development", "to": "nxs_national_complex",  "type": "developing",     "label": "Phase 2 Skill Shot Academy (active)"},
            {"from": "lpf_foundation_inc", "to": "nxs_national_complex","type": "uses_facility", "label": "Community programs run on NXS campus"},
        ],
        "active_initiatives": [{"title": i.title, "status": i.status.value, "progress": i.progress_pct, "owner": i.owner_entity.value} for i in active_inits[:5]],
        "active_development": [{"name": p.project_name, "phase": p.phase.value, "investment": float(p.total_investment or 0), "entity": p.entity_type.value} for p in active_dev[:5]],
        "consolidated_targets": {
            "5yr_combined_revenue": 34_200_000,
            "5yr_net_income":       11_500_000,
            "youth_by_year5":       20_000,
            "equipment_pieces_5yr": 38_000,
            "jobs_by_year5":        100,
            "irr":                  36.8,
            "payback_years":        3.1,
        }
    }


# ── Routes — Business Plans ───────────────────────────────────────────────────

@router.get("/business-plans", response_model=list[BusinessPlanResponse])
async def list_business_plans(
    entity_type: Optional[LegalEntity] = Query(None),
    section:     Optional[BusinessPlanSection] = Query(None),
    approved_only: bool = Query(False),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(BusinessPlan)
    if entity_type:   query = query.where(BusinessPlan.entity_type == entity_type)
    if section:       query = query.where(BusinessPlan.section == section)
    if approved_only: query = query.where(BusinessPlan.is_approved == True)
    result = await db.execute(query.order_by(BusinessPlan.entity_type, BusinessPlan.section, BusinessPlan.version.desc()))
    plans  = result.scalars().all()
    return [
        BusinessPlanResponse(
            id=p.id, entity_type=p.entity_type, section=p.section,
            version=p.version, title=p.title, content=p.content,
            ai_generated=p.ai_generated, word_count=p.word_count,
            last_reviewed=p.last_reviewed, reviewer=p.reviewer,
            is_approved=p.is_approved, created_at=p.created_at,
        )
        for p in plans
    ]


@router.post("/business-plans/{entity_type}/{section}", response_model=BusinessPlanResponse)
async def generate_business_plan_section(
    entity_type: LegalEntity,
    section:     BusinessPlanSection,
    req:         BPGenerateRequest,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Claude writes or rewrites a specific business plan section for an entity.
    Audience-tuned: investor / grant / board / bank / internal.
    Automatically increments version if a prior section exists.
    """
    entity_details = ENTITY_DETAILS.get(entity_type, {})
    kpis = await _pull_live_kpis(db)

    # Get existing version number
    prev = await db.execute(
        select(func.max(BusinessPlan.version)).where(
            and_(BusinessPlan.entity_type == entity_type, BusinessPlan.section == section)
        )
    )
    version = (prev.scalar() or 0) + 1

    SECTION_INSTRUCTIONS = {
        BusinessPlanSection.EXECUTIVE_SUMMARY:    "Write a compelling 1-page executive summary. Lead with mission/problem, then solution, team, market, and financials. Close with funding ask or vision statement.",
        BusinessPlanSection.COMPANY_OVERVIEW:     "Write a comprehensive company overview covering legal structure, founding story, location advantages (Iron Range/Duluth-Superior), current operations, and market position.",
        BusinessPlanSection.MARKET_ANALYSIS:      "Write a thorough market analysis: U.S. youth sports market ($19B+), Iron Range regional demand, competitive landscape, NXS's unique positioning, and growth drivers.",
        BusinessPlanSection.COMPETITIVE_ANALYSIS: "Write a competitive analysis. Key differentiators: PuttView AR exclusivity (200-mile radius), 501(c)(3) mission trust, vertically integrated model, Foundation Card ecosystem, 223,500 sqft campus.",
        BusinessPlanSection.PRODUCTS_SERVICES:    "Write a detailed products & services section covering all revenue streams: facility operations, memberships, tournaments, Skill Shot Academy Phase 2, Foundation programs, Replay Store, Foundation Card.",
        BusinessPlanSection.MARKETING_STRATEGY:   "Write a marketing strategy covering tournament attraction, Foundation Card member acquisition, Phase 2 Skill Shot Academy launch, #TimeToLevelUP brand, and digital/community engagement.",
        BusinessPlanSection.OPERATIONS:           "Write an operations section covering facility management, technology stack (SportsKey, OneCause, WooCommerce, QuickBooks, Stripe, TrackMan, PuttView AR), staffing model, and ISG engineering partnership.",
        BusinessPlanSection.MANAGEMENT_TEAM:      "Write a management team section featuring Shaun Marline (Executive Director / Founder), board structure (15-17 directors, 7 committees), and advisory expertise across legal, finance, sports, healthcare, and technology.",
        BusinessPlanSection.FINANCIAL_PROJECTIONS:"Write financial projections covering Phase 1 ($1,847,000 Year 1, 20% CAGR), Phase 2 Skill Shot Academy ($3,803,004 Year 1), 5-year combined ($34.2M revenue, $11.5M net income), IRR 36.8%, payback 3.1 years.",
        BusinessPlanSection.FUNDING_REQUEST:      "Write a funding request section. Specify Phase 2 $4,650,000 ask: SBA 504 $2M, naming rights $1M, state grants $750K, crowdfunding $900K. Explain use of funds, return projections, and timeline.",
        BusinessPlanSection.EXIT_STRATEGY:        "Write an exit strategy section covering franchise model ($50K-$100K/location fee, 5-7% royalties), potential acquisition by regional hospital system or sports management group, and endowment building ($10M target).",
        BusinessPlanSection.RISK_ANALYSIS:        "Write a risk analysis covering: revenue concentration (8 diversified streams mitigate), seasonal variance (memberships + TCO lease smooth), Phase 2 capital access (multi-source financing), competition (PuttView exclusivity + mission), key personnel.",
        BusinessPlanSection.APPENDIX:             "Write an appendix overview listing supporting materials: financial model tabs, ISG engineering documents, LPF grant proposal, board governance package, and NXS campus specifications.",
    }

    AUDIENCE_CONTEXT = {
        "investor": "You are writing for equity investors or debt partners seeking financial returns. Emphasize IRR, payback, revenue growth, and risk mitigation.",
        "grant":    "You are writing for IRRRB, MN DEED, LCCMR, GMRPTC, or foundation grant bodies. Emphasize community impact, youth served, job creation, Iron Range economic development.",
        "board":    "You are writing for the LPF Board of Directors. Emphasize governance, strategy, program ratios, and board responsibilities.",
        "bank":     "You are writing for bank or SBA loan underwriters. Emphasize cash flow coverage, collateral, management experience, and repayment capacity.",
        "internal": "You are writing an internal working document. Be thorough, specific, and operational.",
    }

    entity_name = entity_details.get("legal_name", entity_type.value)
    entity_desc = entity_details.get("description", "")

    system = (
        f"You are the business plan writer for {NXS_ECOSYSTEM} "
        f"Entity: {entity_name} | Section: {section.value.replace('_', ' ').title()} | "
        f"Version: {version} | Word count target: ~{req.word_count} words. "
        f"{AUDIENCE_CONTEXT.get(req.audience, '')} "
        f"Tone: {req.tone}. "
        f"{SECTION_INSTRUCTIONS.get(section, 'Write this business plan section comprehensively.')} "
        "Use actual financial data provided. No JSON. Formatted prose with headers."
    )
    prompt = (
        f"Entity: {entity_name}\n"
        f"Entity type: {entity_type.value}\n"
        f"Description: {entity_desc}\n"
        f"Audience: {req.audience}\n"
        f"Additional focus: {req.focus or 'comprehensive, data-driven'}\n\n"
        f"Live KPIs:\n{json.dumps(kpis, indent=2)}\n\n"
        f"Full ecosystem context provided in system prompt."
    )

    try:
        content = await _claude(system, prompt, max_tokens=req.word_count * 2)
        word_count = len(content.split())
        bp = BusinessPlan(
            id=str(uuid.uuid4()), entity_type=entity_type, section=section,
            version=version, title=f"{entity_name} — {section.value.replace('_',' ').title()} (v{version})",
            content=content.strip(), ai_generated=True, word_count=word_count,
        )
        db.add(bp)
        await db.flush()
        return BusinessPlanResponse(
            id=bp.id, entity_type=bp.entity_type, section=bp.section,
            version=bp.version, title=bp.title, content=bp.content,
            ai_generated=True, word_count=word_count, last_reviewed=None,
            reviewer=None, is_approved=False, created_at=bp.created_at,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Business plan generation error: {e}")


@router.patch("/business-plans/{plan_id}", response_model=BusinessPlanResponse)
async def update_business_plan(
    plan_id: str, req: BusinessPlanUpdate,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    p = await db.get(BusinessPlan, plan_id)
    if not p:
        raise HTTPException(status_code=404, detail="Business plan section not found")
    for k, v in req.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    if req.content:
        p.word_count = len(req.content.split())
        p.ai_generated = False
    await db.flush()
    return BusinessPlanResponse(
        id=p.id, entity_type=p.entity_type, section=p.section, version=p.version,
        title=p.title, content=p.content, ai_generated=p.ai_generated,
        word_count=p.word_count, last_reviewed=p.last_reviewed, reviewer=p.reviewer,
        is_approved=p.is_approved, created_at=p.created_at,
    )


@router.delete("/business-plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_business_plan(plan_id: str, current_user: User = Depends(require_role(UserRole.ADMIN)), db: AsyncSession = Depends(get_db)):
    p = await db.get(BusinessPlan, plan_id)
    if not p:
        raise HTTPException(status_code=404, detail="Not found")
    await db.delete(p)
    await db.flush()


# ── Routes — Strategic Initiatives ───────────────────────────────────────────

@router.post("/initiatives/seed", status_code=status.HTTP_201_CREATED)
async def seed_initiatives(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Seed canonical NXS strategic initiatives."""
    existing_r = await db.execute(select(StrategicInitiative.title))
    existing   = {r[0] for r in existing_r.all()}
    created = 0
    for seed in STRATEGIC_SEEDS:
        if seed["title"] in existing:
            continue
        i = StrategicInitiative(id=str(uuid.uuid4()), **seed)
        db.add(i)
        created += 1
    await db.flush()
    return {"seeded": created}


@router.get("/initiatives", response_model=list[InitiativeResponse])
async def list_initiatives(
    status_:      Optional[InitiativeStatus]  = Query(None, alias="status"),
    priority:     Optional[InitiativePriority]= Query(None),
    entity_type:  Optional[LegalEntity]       = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(StrategicInitiative)
    if status_:    query = query.where(StrategicInitiative.status == status_)
    if priority:   query = query.where(StrategicInitiative.priority == priority)
    if entity_type:query = query.where(StrategicInitiative.owner_entity == entity_type)
    query = query.order_by(StrategicInitiative.priority, StrategicInitiative.target_date)
    result = await db.execute(query)
    return [
        InitiativeResponse(
            id=i.id, title=i.title, description=i.description,
            owner_entity=i.owner_entity, entities_involved=i.entities_involved,
            status=i.status, priority=i.priority, target_date=i.target_date,
            budget_required=float(i.budget_required) if i.budget_required else None,
            budget_approved=float(i.budget_approved) if i.budget_approved else None,
            kpi_target=i.kpi_target, kpi_actual=i.kpi_actual,
            progress_pct=i.progress_pct, created_at=i.created_at,
        )
        for i in result.scalars().all()
    ]


@router.post("/initiatives", response_model=InitiativeResponse, status_code=status.HTTP_201_CREATED)
async def create_initiative(req: InitiativeCreate, current_user: User = Depends(require_role(UserRole.STAFF)), db: AsyncSession = Depends(get_db)):
    i = StrategicInitiative(id=str(uuid.uuid4()), status=InitiativeStatus.IDENTIFIED, progress_pct=0, **req.model_dump())
    db.add(i)
    await db.flush()
    return InitiativeResponse(
        id=i.id, title=i.title, description=i.description, owner_entity=i.owner_entity,
        entities_involved=i.entities_involved, status=i.status, priority=i.priority,
        target_date=i.target_date,
        budget_required=float(i.budget_required) if i.budget_required else None,
        budget_approved=float(i.budget_approved) if i.budget_approved else None,
        kpi_target=i.kpi_target, kpi_actual=i.kpi_actual, progress_pct=i.progress_pct,
        created_at=i.created_at,
    )


@router.patch("/initiatives/{initiative_id}", response_model=InitiativeResponse)
async def update_initiative(initiative_id: str, req: InitiativeUpdate, current_user: User = Depends(require_role(UserRole.STAFF)), db: AsyncSession = Depends(get_db)):
    i = await db.get(StrategicInitiative, initiative_id)
    if not i:
        raise HTTPException(status_code=404, detail="Initiative not found")
    for k, v in req.model_dump(exclude_none=True).items():
        setattr(i, k, v)
    await db.flush()
    return InitiativeResponse(
        id=i.id, title=i.title, description=i.description, owner_entity=i.owner_entity,
        entities_involved=i.entities_involved, status=i.status, priority=i.priority,
        target_date=i.target_date,
        budget_required=float(i.budget_required) if i.budget_required else None,
        budget_approved=float(i.budget_approved) if i.budget_approved else None,
        kpi_target=i.kpi_target, kpi_actual=i.kpi_actual, progress_pct=i.progress_pct,
        created_at=i.created_at,
    )


@router.post("/initiatives/{initiative_id}/ai-brief")
async def initiative_ai_brief(initiative_id: str, current_user: User = Depends(require_role(UserRole.STAFF)), db: AsyncSession = Depends(get_db)):
    """Claude writes a concise initiative status brief for leadership."""
    i = await db.get(StrategicInitiative, initiative_id)
    if not i:
        raise HTTPException(status_code=404, detail="Initiative not found")
    system = (
        "You are the chief of staff AI for the NXS ecosystem. "
        "Write a 3-paragraph initiative brief: (1) status and progress, "
        "(2) key risks or blockers, (3) recommended next actions. "
        "Be specific and action-oriented. No JSON."
    )
    prompt = (
        f"Initiative: {i.title}\n"
        f"Status: {i.status.value} | Progress: {i.progress_pct}%\n"
        f"Priority: {i.priority.value} | Owner: {i.owner_entity.value}\n"
        f"Target date: {i.target_date}\n"
        f"Budget required: ${float(i.budget_required or 0):,.0f} | Approved: ${float(i.budget_approved or 0):,.0f}\n"
        f"KPI target: {i.kpi_target}\n"
        f"KPI actual: {i.kpi_actual or 'Not yet tracked'}\n"
        f"Description: {i.description}"
    )
    try:
        brief = await _claude(system, prompt, max_tokens=400)
        return {"initiative_id": initiative_id, "title": i.title, "brief": brief.strip(), "generated_at": datetime.utcnow()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Routes — Development Pipeline ─────────────────────────────────────────────

@router.post("/development/seed", status_code=status.HTTP_201_CREATED)
async def seed_dev_projects(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Seed NGP Development canonical project pipeline."""
    existing_r = await db.execute(select(DevelopmentProject.project_name))
    existing   = {r[0] for r in existing_r.all()}
    created = 0
    for seed in NGP_SEED_PROJECTS:
        if seed["project_name"] in existing:
            continue
        p = DevelopmentProject(id=str(uuid.uuid4()), is_active=True, **seed)
        db.add(p)
        created += 1
    await db.flush()
    return {"seeded": created, "total_projects": len(NGP_SEED_PROJECTS)}


@router.get("/development", response_model=list[DevProjectResponse])
async def list_dev_projects(
    status_:     Optional[DevelopmentProjectStatus] = Query(None, alias="status"),
    entity_type: Optional[LegalEntity]              = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    query = select(DevelopmentProject).where(DevelopmentProject.is_active == True)
    if status_:     query = query.where(DevelopmentProject.status == status_)
    if entity_type: query = query.where(DevelopmentProject.entity_type == entity_type)
    result = await db.execute(query.order_by(DevelopmentProject.status, DevelopmentProject.target_completion))
    return [_to_dev_response(p) for p in result.scalars().all()]


@router.post("/development", response_model=DevProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_dev_project(req: DevProjectCreate, current_user: User = Depends(require_role(UserRole.STAFF)), db: AsyncSession = Depends(get_db)):
    p = DevelopmentProject(id=str(uuid.uuid4()), status=DevelopmentProjectStatus.PIPELINE, is_active=True, spent_to_date=Decimal("0"), **req.model_dump())
    db.add(p)
    await db.flush()
    return _to_dev_response(p)


@router.patch("/development/{project_id}", response_model=DevProjectResponse)
async def update_dev_project(project_id: str, req: DevProjectUpdate, current_user: User = Depends(require_role(UserRole.STAFF)), db: AsyncSession = Depends(get_db)):
    p = await db.get(DevelopmentProject, project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    for k, v in req.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    await db.flush()
    return _to_dev_response(p)


@router.post("/development/{project_id}/report")
async def dev_project_report(project_id: str, current_user: User = Depends(require_role(UserRole.STAFF)), db: AsyncSession = Depends(get_db)):
    """Claude status report for a development project."""
    p = await db.get(DevelopmentProject, project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    system = (
        "You are the development director AI for NGP Development / NXS ecosystem. "
        "Write a 3-paragraph project status report: (1) project summary and current phase, "
        "(2) financial status and spend tracking, (3) next milestones and risks. "
        "Professional construction/development report tone. No JSON."
    )
    prompt = (
        f"Project: {p.project_name}\n"
        f"Phase: {p.phase.value} | Status: {p.status.value}\n"
        f"Total investment: ${float(p.total_investment or 0):,.0f} | Spent: ${float(p.spent_to_date or 0):,.0f} ({float(p.spent_to_date or 0)/max(float(p.total_investment or 1),1)*100:.0f}%)\n"
        f"Projected annual revenue: ${float(p.projected_revenue or 0):,.0f}\n"
        f"Expected ROI: {p.expected_roi_pct or '—'}% | Payback: {p.payback_years or '—'} years\n"
        f"Target completion: {p.target_completion}\n"
        f"Engineer: {p.engineer or 'ISG Engineering'} | Project #: {p.project_number or 'ISG #24688001'}\n"
        f"Jobs created: {p.jobs_created or 0}\n"
        f"Description: {p.description}"
    )
    try:
        report = await _claude(system, prompt, max_tokens=500)
        return {"project_id": project_id, "project_name": p.project_name, "report": report.strip(), "generated_at": datetime.utcnow()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Routes — KPI Dashboard ────────────────────────────────────────────────────

@router.get("/kpi-dashboard")
async def kpi_dashboard(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Cross-entity KPI dashboard — live data from all operational modules."""
    kpis = await _pull_live_kpis(db)

    # Development totals
    dev_r = await db.execute(select(DevelopmentProject).where(DevelopmentProject.is_active == True))
    projects = dev_r.scalars().all()
    total_investment = sum(float(p.total_investment or 0) for p in projects)
    total_spent      = sum(float(p.spent_to_date or 0) for p in projects)
    active_projects  = sum(1 for p in projects if p.status == DevelopmentProjectStatus.ACTIVE)
    pipeline_projects= sum(1 for p in projects if p.status == DevelopmentProjectStatus.PIPELINE)
    projected_rev    = sum(float(p.projected_revenue or 0) for p in projects)

    # Initiatives
    init_r  = await db.execute(select(StrategicInitiative))
    inits   = init_r.scalars().all()
    critical_active = sum(1 for i in inits if i.priority == InitiativePriority.CRITICAL and i.status == InitiativeStatus.ACTIVE)
    avg_progress = round(sum(i.progress_pct for i in inits) / len(inits), 0) if inits else 0

    # Business plans
    bp_r     = await db.execute(select(func.count(BusinessPlan.id)))
    bp_count = bp_r.scalar() or 0
    approved_r = await db.execute(select(func.count(BusinessPlan.id)).where(BusinessPlan.is_approved == True))
    approved_count = approved_r.scalar() or 0

    return {
        "as_of": date.today().isoformat(),
        "nexus_domes": {
            "revenue_ytd":      kpis["revenue_ytd"],
            "annual_target":    1_847_000,
            "pacing_pct":       round(kpis["revenue_ytd"] / 1_847_000 * 100, 1),
            "bookings_ytd":     kpis["bookings_ytd"],
            "active_members":   kpis["active_members"],
        },
        "lpf_foundation": {
            "scholarships_awarded_ytd":  kpis["scholarships_ytd"],
            "grants_awarded_ytd":        kpis["grants_awarded_ytd"],
            "annual_revenue_target":     1_847_000,
            "program_service_ratio":     0.85,
            "youth_target_year5":        20_000,
            "grant_pipeline_targets":    ["IRRRB", "MN DEED", "LCCMR", "GMRPTC"],
        },
        "ngp_development": {
            "total_investment_all_phases": total_investment,
            "total_spent_to_date":         total_spent,
            "spend_pct":                   round(total_spent / max(total_investment, 1) * 100, 1),
            "active_projects":             active_projects,
            "pipeline_projects":           pipeline_projects,
            "projected_annual_revenue":    projected_rev,
            "phase2_investment":           4_650_000,
            "phase2_year1_revenue":        3_803_004,
        },
        "consolidated": {
            "total_entities":      4,
            "entities":            ["nexus_domes_inc", "nxs_national_complex", "lpf_foundation_inc", "ngp_development"],
            "5yr_revenue_target":  34_200_000,
            "5yr_net_income":      11_500_000,
            "irr":                 36.8,
            "payback_years":       3.1,
            "jobs_target_yr5":     100,
        },
        "strategic": {
            "total_initiatives":      len(inits),
            "critical_active":        critical_active,
            "avg_progress_pct":       avg_progress,
            "business_plan_sections": bp_count,
            "approved_sections":      approved_count,
        },
    }


# ── Routes — AI Reports ───────────────────────────────────────────────────────

@router.post("/report/entity/{entity_type}")
async def entity_report(
    entity_type: LegalEntity,
    audience:    str = Query("investor", regex="^(investor|grant|board|bank|internal)$"),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Claude entity-specific narrative report."""
    kpis = await _pull_live_kpis(db)
    entity_details = ENTITY_DETAILS.get(entity_type, {})
    AUDIENCE_INST = {
        "investor": "Write for equity investors seeking financial return. Lead with IRR, revenue, and growth.",
        "grant":    "Write for IRRRB/MN DEED grant reviewers. Lead with community impact, youth served, job creation, Iron Range economic development.",
        "board":    "Write for the Board of Directors. Cover mission advancement, financial health, and strategic priorities.",
        "bank":     "Write for bank underwriters. Cover cash flow, collateral, repayment capacity.",
        "internal": "Internal executive summary. Operational, strategic, data-specific.",
    }
    system = (
        f"You are the CEO of the NXS ecosystem. {AUDIENCE_INST[audience]} "
        "Write a comprehensive 4-5 paragraph report on this specific entity. "
        "Reference actual financial data. No JSON. Professional prose."
    )
    prompt = (
        f"Entity: {entity_details.get('legal_name', entity_type.value)}\n"
        f"Description: {entity_details.get('description', '')}\n"
        f"Mission: {entity_details.get('mission', '')}\n\n"
        f"Full ecosystem context:\n{NXS_ECOSYSTEM[:2000]}\n\n"
        f"Live KPIs:\n{json.dumps(kpis, indent=2)}"
    )
    try:
        report = await _claude(system, prompt, max_tokens=1200)
        return {"entity": entity_type.value, "audience": audience, "report": report.strip(), "generated_at": datetime.utcnow()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/report/consolidated")
async def consolidated_report(
    audience:    str = Query("investor", regex="^(investor|grant|board|bank|internal)$"),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Full consolidated multi-entity report across all 4 NXS entities."""
    kpis = await _pull_live_kpis(db)
    dev_r = await db.execute(select(DevelopmentProject).where(DevelopmentProject.status.in_([DevelopmentProjectStatus.ACTIVE, DevelopmentProjectStatus.COMPLETE])))
    projects = dev_r.scalars().all()
    init_r  = await db.execute(select(StrategicInitiative).where(StrategicInitiative.status == InitiativeStatus.ACTIVE))
    initiatives = init_r.scalars().all()

    AUDIENCE_INST = {
        "investor": "Write for equity investors and capital partners. Lead with financial returns, IRR, payback, and 5-year upside. Include all four entities.",
        "grant":    "Write for IRRRB, MN DEED, LCCMR grant review committees. Lead with community impact, youth served, regional economic development, job creation, and Iron Range revitalization.",
        "board":    "Write for the Board of Directors. Strategic, financial, governance-focused. Cover all entities and key priorities.",
        "bank":     "Write for lenders. Cover consolidated cash flow, collateral, asset base ($9.85M campus), and repayment capacity.",
        "internal": "Comprehensive internal consolidated executive report. All entities, all KPIs, all priorities.",
    }

    system = (
        f"You are the CEO of the NXS ecosystem. {AUDIENCE_INST[audience]} "
        "Write a comprehensive 5-7 paragraph consolidated report covering all four entities: "
        "Nexus Domes Inc., NXS National Complex, Level Playing Field Foundation, and NGP Development. "
        "Weave the entities together — show how commercial revenue enables charitable mission, "
        "how NGP Development creates the physical infrastructure, and how the integrated ecosystem "
        "creates a flywheel effect greater than the sum of its parts. "
        "Reference real financial data. No JSON. Professional narrative."
    )
    prompt = (
        f"Audience: {audience}\n"
        f"Report date: {date.today()}\n\n"
        f"Full ecosystem:\n{NXS_ECOSYSTEM}\n\n"
        f"Live KPIs: {json.dumps(kpis)}\n"
        f"Active development projects: {[p.project_name for p in projects]}\n"
        f"Active strategic initiatives: {[i.title for i in initiatives[:5]]}"
    )
    try:
        report = await _claude(system, prompt, max_tokens=2000)
        return {
            "entities": ["nexus_domes_inc", "nxs_national_complex", "lpf_foundation_inc", "ngp_development"],
            "audience": audience,
            "report":   report.strip(),
            "key_metrics": kpis,
            "generated_at": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/report/investor")
async def investor_deck_narrative(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Claude investor deck narrative — chapter by chapter."""
    kpis = await _pull_live_kpis(db)
    system = (
        f"You are the CEO of {NXS_ECOSYSTEM} "
        "Write an investor deck narrative in chapter format. "
        "Return ONLY valid JSON: "
        '{"title": "string", "subtitle": "string", '
        '"chapters": [{"chapter": "string", "headline": "string", "body": "2-3 sentences", "data_point": "string"}], '
        '"investment_ask": "string", "use_of_funds": ["string"], "returns": "string", "closing": "string"}. '
        "Chapters: Problem, Solution, Market, Business Model, Traction, Phase 2 Catalyst (PuttView/Skill Shot), "
        "Financials, Team, Investment Opportunity. No preamble."
    )
    prompt = (
        f"Investor deck for NXS ecosystem — all 4 entities\n"
        f"Key data: Phase 1 $1.847M/yr | Phase 2 $3.8M/yr (Year 3) | 5-yr $34.2M combined\n"
        f"IRR: 36.8% | Payback: 3.1yr | Phase 2 ask: $4.65M\n"
        f"PuttView AR: EXCLUSIVE 200 miles | 137% ROI\n"
        f"Live KPIs: {json.dumps(kpis)}"
    )
    try:
        raw  = await _claude(system, prompt, max_tokens=1500)
        data = _parse_json(raw)
        return {**data, "generated_at": datetime.utcnow().isoformat()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/report/grant-deck")
async def grant_deck_narrative(
    funder:      str = Query("IRRRB", regex="^(IRRRB|MN_DEED|LCCMR|GMRPTC|general)$"),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Claude grant narrative deck tailored to specific funder."""
    kpis = await _pull_live_kpis(db)
    FUNDER_FOCUS = {
        "IRRRB":   "Iron Range Resources & Rehabilitation Board: Iron Range economic development, job creation (35→100+ jobs), tourism infrastructure, youth retention in the region, regional economic anchor.",
        "MN_DEED": "Minnesota DEED: workforce development, community economic vitality, youth-to-workforce pipeline, 100+ jobs, Foundation Card local business ecosystem.",
        "LCCMR":   "LCCMR: outdoor recreation infrastructure, Superior Hiking Trail connectivity, Willard Munger State Trail access, environmental stewardship, public outdoor access.",
        "GMRPTC":  "Greater MN Regional Parks & Trails Commission: regional recreation infrastructure, park connectivity, public access, multi-modal trail integration.",
        "general": "General grant body: community impact, youth served, equity, economic development, 501(c)(3) mission.",
    }
    system = (
        f"You are the grant director for {NXS_ECOSYSTEM} "
        f"Write a grant narrative deck for {funder}: {FUNDER_FOCUS.get(funder, '')} "
        "Return ONLY valid JSON: "
        '{"title": "string", "funder": "string", '
        '"sections": [{"section": "string", "content": "2-3 sentences", "data": "key metric or quote"}], '
        '"ask": "string", "outcomes": ["string"], "closing": "string"}. '
        "Sections: Problem, Solution, Community Impact, Economic Impact, Program Details, "
        "Financial Stewardship, Evaluation, Sustainability, Request. No preamble."
    )
    prompt = f"Funder: {funder}\nFocus: {FUNDER_FOCUS.get(funder,'')}\nKPIs: {json.dumps(kpis)}\nEcosystem:\n{NXS_ECOSYSTEM[:1500]}"
    try:
        raw  = await _claude(system, prompt, max_tokens=1200)
        data = _parse_json(raw)
        return {**data, "generated_at": datetime.utcnow().isoformat()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/strategic-plan")
async def strategic_plan(
    horizon_years: int = Query(5, ge=1, le=10),
    focus_entity:  Optional[LegalEntity] = Query(None),
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Claude writes a comprehensive strategic plan."""
    kpis = await _pull_live_kpis(db)
    init_r = await db.execute(select(StrategicInitiative).where(StrategicInitiative.status.in_([InitiativeStatus.ACTIVE, InitiativeStatus.PLANNING])))
    initiatives = init_r.scalars().all()

    entity_scope = ENTITY_DETAILS.get(focus_entity, {}).get("legal_name", "Full NXS Ecosystem") if focus_entity else "Full NXS Ecosystem — All Four Entities"

    system = (
        f"You are the chief strategy officer for {NXS_ECOSYSTEM} "
        f"Write a {horizon_years}-year strategic plan for: {entity_scope}. "
        "Return ONLY valid JSON: "
        '{"vision_statement": "string", "strategic_pillars": ["string"], '
        '"years": [{"year": 1, "theme": "string", "priorities": ["string"], '
        '"revenue_target": 0, "milestone": "string"}], '
        '"cross_entity_synergies": ["string"], "risk_mitigation": ["string"], '
        '"success_metrics": ["string"], "closing_statement": "string"}. '
        "Be specific with revenue targets and milestones per year. No preamble."
    )
    prompt = (
        f"Horizon: {horizon_years} years | Scope: {entity_scope}\n"
        f"Active initiatives: {[i.title for i in initiatives]}\n"
        f"Live KPIs: {json.dumps(kpis)}\n"
        f"5-year targets: $34.2M revenue | 20,000 youth | 38,000 equipment pieces | 100+ jobs"
    )
    try:
        raw  = await _claude(system, prompt, max_tokens=1500)
        data = _parse_json(raw)
        return {**data, "entity_scope": entity_scope, "horizon_years": horizon_years, "generated_at": datetime.utcnow().isoformat()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/swot/{entity_type}", response_model=SWOTAnalysis)
async def swot_analysis(
    entity_type: LegalEntity,
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """Claude SWOT analysis for a specific entity."""
    entity_details = ENTITY_DETAILS.get(entity_type, {})
    system = (
        f"You are the strategy analyst for {NXS_ECOSYSTEM} "
        "Conduct a thorough SWOT analysis for the specified entity. "
        "Return ONLY valid JSON: "
        '{"strengths": ["string"], "weaknesses": ["string"], '
        '"opportunities": ["string"], "threats": ["string"], '
        '"narrative": "2-paragraph SWOT summary with strategic implications"}. '
        "Be specific — reference actual assets, capabilities, market conditions. 4-5 items each quadrant. No preamble."
    )
    prompt = (
        f"Entity: {entity_details.get('legal_name', entity_type.value)}\n"
        f"Type: {entity_details.get('entity_structure', '')}\n"
        f"Description: {entity_details.get('description', '')}\n"
        f"Mission: {entity_details.get('mission', '')}"
    )
    try:
        raw  = await _claude(system, prompt, max_tokens=800)
        data = _parse_json(raw)
        return SWOTAnalysis(
            entity_type=entity_type,
            strengths=data.get("strengths", []),
            weaknesses=data.get("weaknesses", []),
            opportunities=data.get("opportunities", []),
            threats=data.get("threats", []),
            ai_narrative=data.get("narrative", ""),
            generated_at=datetime.utcnow(),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/org-memo")
async def org_memo(
    subject:     str = Query(...),
    from_entity: LegalEntity = Query(LegalEntity.NEXUS_DOMES),
    to_entity:   LegalEntity = Query(LegalEntity.LPF_FOUNDATION),
    body_context:str = Query(...),
    current_user: User = Depends(require_role(UserRole.STAFF)),
):
    """Claude drafts an inter-entity governance memo."""
    from_name = ENTITY_DETAILS.get(from_entity, {}).get("legal_name", from_entity.value)
    to_name   = ENTITY_DETAILS.get(to_entity,   {}).get("legal_name", to_entity.value)
    system = (
        "You are the CEO of the NXS ecosystem. "
        "Draft a formal inter-entity governance memorandum. "
        "Format: TO / FROM / DATE / RE / body / action requested. "
        "Professional, clear, board-appropriate."
    )
    prompt = (
        f"TO: {to_name}\nFROM: Shaun Marline, CEO | {from_name}\n"
        f"DATE: {date.today().strftime('%B %d, %Y')}\nRE: {subject}\n\n"
        f"Context: {body_context}"
    )
    try:
        memo = await _claude(system, prompt, max_tokens=700)
        return {"from": from_name, "to": to_name, "subject": subject, "memo": memo.strip(), "generated_at": datetime.utcnow()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
