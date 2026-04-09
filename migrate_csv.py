"""
Database Migration Script — Seeds PostgreSQL from existing CSV files.
Run once after `alembic upgrade head` to populate the database.

Usage:
    python scripts/migrate_csv.py

Requirements:
    - DATABASE_URL set in .env
    - PostgreSQL running (docker compose up -d db)
    - Tables already created (alembic upgrade head)
    - CSV files in data/ directory
"""

import asyncio
import logging
import os
import sys
import uuid
from datetime import datetime, date
from decimal import Decimal
from pathlib import Path

import pandas as pd
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://sportai:password@localhost:5432/sportai")
DATA_DIR = Path("data/csv")

# ── Lazy import models after engine is set up ─────────────────────────────────
# (avoids circular import with config.py)

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# ── Helpers ───────────────────────────────────────────────────────────────────

def safe_str(val, default="") -> str:
    if pd.isna(val): return default
    return str(val).strip()

def safe_date(val) -> date:
    if pd.isna(val): return date.today()
    try:
        return pd.to_datetime(val).date()
    except Exception:
        return date.today()

def safe_float(val, default=0.0) -> float:
    if pd.isna(val): return default
    try: return float(val)
    except Exception: return default

def safe_int(val, default=0) -> int:
    if pd.isna(val): return default
    try: return int(float(val))
    except Exception: return default

def new_id() -> str:
    return str(uuid.uuid4())

# ── Facilities (seed from constants, not CSV) ─────────────────────────────────

async def seed_facilities(db: AsyncSession):
    from models.domain import Facility, FacilityType
    facilities = [
        Facility(id="fac-large-dome",   name="Large Dome",       type=FacilityType.LARGE_DOME,    sqft=171700, capacity=800, ffe_elevation=1252, dimensions="294x584"),
        Facility(id="fac-smaller-dome", name="Smaller Dome",     type=FacilityType.SMALLER_DOME,  sqft=36100,  capacity=400, ffe_elevation=1286),
        Facility(id="fac-health",       name="Health Center",    type=FacilityType.HEALTH_CENTER,  sqft=15700,  capacity=100),
        Facility(id="fac-soccer-a",     name="Soccer Field A",   type=FacilityType.OUTDOOR_SOCCER, sqft=None,   capacity=200, dimensions="195x330"),
        Facility(id="fac-soccer-b",     name="Soccer Field B",   type=FacilityType.OUTDOOR_SOCCER, sqft=None,   capacity=200, dimensions="195x330"),
        Facility(id="fac-hockey",       name="Hockey Rink",      type=FacilityType.HOCKEY_RINK,    sqft=None,   capacity=300),
        Facility(id="fac-campground",   name="Campground",       type=FacilityType.CAMPGROUND,     sqft=None,   capacity=500),
    ]
    for f in facilities:
        db.add(f)
    await db.commit()
    log.info(f"✅ Seeded {len(facilities)} facilities")

# ── Members ───────────────────────────────────────────────────────────────────

async def seed_members(db: AsyncSession):
    from models.domain import Member, MembershipTier
    from models.user import User, UserRole
    from core.auth import hash_password

    csv_path = DATA_DIR / "members.csv"
    if not csv_path.exists():
        log.warning(f"⚠️  {csv_path} not found — skipping members")
        return

    df = pd.read_csv(csv_path)
    log.info(f"Migrating {len(df)} members...")

    TIER_MAP = {
        "Elite":       MembershipTier.ELITE_PERFORMANCE,
        "Championship":MembershipTier.CHAMPIONSHIP,
        "Premium":     MembershipTier.PREMIER,
        "Premier":     MembershipTier.PREMIER,
        "Community":   MembershipTier.COMMUNITY,
        "Youth":       MembershipTier.YOUTH_SENIOR,
        "Senior":      MembershipTier.YOUTH_SENIOR,
    }

    count = 0
    for _, row in df.iterrows():
        user_id = new_id()
        name_parts = safe_str(row.get("name", "Member User")).split(" ", 1)
        first = name_parts[0]
        last  = name_parts[1] if len(name_parts) > 1 else "User"
        email = safe_str(row.get("email", f"member{row.get('member_id',count)}@nxs.local"))

        # Create user record
        user = User(
            id=user_id,
            email=email,
            display_name=f"{first} {last}",
            hashed_pw=hash_password("changeme123"),  # Force reset on first login
            role=UserRole.MEMBER,
            is_active=safe_str(row.get("status", "active")).lower() == "active",
        )
        db.add(user)

        # Tier mapping
        raw_tier = safe_str(row.get("tier", "Community"))
        tier = next((v for k, v in TIER_MAP.items() if k.lower() in raw_tier.lower()), MembershipTier.COMMUNITY)

        member = Member(
            id=new_id(),
            user_id=user_id,
            first_name=first,
            last_name=last,
            email=email,
            tier=tier,
            join_date=safe_date(row.get("join_date")),
            last_visit=pd.to_datetime(row.get("last_visit")) if pd.notna(row.get("last_visit", None)) else None,
            is_active=safe_str(row.get("status", "active")).lower() == "active",
            lifetime_value=Decimal(str(safe_float(row.get("donation_total", 0)))),
        )
        db.add(member)
        count += 1

    await db.commit()
    log.info(f"✅ Migrated {count} members")

# ── Sponsors ──────────────────────────────────────────────────────────────────

async def seed_sponsors(db: AsyncSession):
    from models.domain import Sponsor, SponsorTier

    csv_path = DATA_DIR / "sponsors.csv"
    if not csv_path.exists():
        log.warning(f"⚠️  {csv_path} not found — skipping sponsors")
        return

    df = pd.read_csv(csv_path)
    log.info(f"Migrating {len(df)} sponsors...")

    TIER_MAP = {
        "Title":    SponsorTier.TITLE,
        "Diamond":  SponsorTier.TITLE,
        "Platinum": SponsorTier.FOUNDING,
        "Gold":     SponsorTier.PREMIUM,
        "Silver":   SponsorTier.CHAMPION,
        "Bronze":   SponsorTier.ASSOCIATE,
        "Community":SponsorTier.COMMUNITY,
    }

    count = 0
    for _, row in df.iterrows():
        raw_tier = safe_str(row.get("tier", "Community"))
        tier = next((v for k, v in TIER_MAP.items() if k.lower() in raw_tier.lower()), SponsorTier.COMMUNITY)

        sponsor = Sponsor(
            id=new_id(),
            company_name=safe_str(row.get("name", f"Sponsor {count}")),
            tier=tier,
            sector=safe_str(row.get("sector")),
            annual_spend=Decimal(str(safe_float(row.get("spend", 0)))),
            contract_start=safe_date(row.get("start_date")),
            contract_end=date(date.today().year + 2, 12, 31),
            engagement_score=safe_float(row.get("engagement_score", 0.7)),
            is_active=True,
        )
        db.add(sponsor)
        count += 1

    await db.commit()
    log.info(f"✅ Migrated {count} sponsors")

# ── Events ────────────────────────────────────────────────────────────────────

async def seed_events(db: AsyncSession):
    from models.domain import SportEvent, EventCategory

    csv_path = DATA_DIR / "events.csv"
    if not csv_path.exists():
        log.warning(f"⚠️  {csv_path} not found — skipping events")
        return

    df = pd.read_csv(csv_path)
    log.info(f"Migrating {len(df)} events...")

    count = 0
    for _, row in df.iterrows():
        event = SportEvent(
            id=new_id(),
            name=safe_str(row.get("sport", "Event")) + " Event",
            category=EventCategory.REGIONAL_TOURNAMENT,
            sport=safe_str(row.get("sport", "Multi")),
            start_date=safe_date(row.get("date")),
            end_date=safe_date(row.get("date")),
            expected_attendance=safe_int(row.get("expected_attendance", 100)),
            organizer=safe_str(row.get("organizer", "NXS")),
            revenue=Decimal("0"),
            status="upcoming",
        )
        db.add(event)
        count += 1

    await db.commit()
    log.info(f"✅ Migrated {count} events")

# ── Revenue ───────────────────────────────────────────────────────────────────

async def seed_revenue(db: AsyncSession):
    from models.domain import RevenueRecord, RevenueCategory

    csv_path = DATA_DIR / "revenue.csv"
    if not csv_path.exists():
        log.warning(f"⚠️  {csv_path} not found — skipping revenue")
        return

    df = pd.read_csv(csv_path)
    log.info(f"Migrating {len(df)} revenue records...")

    CAT_MAP = {
        "membership":  RevenueCategory.MEMBERSHIP,
        "tournament":  RevenueCategory.TOURNAMENT,
        "event":       RevenueCategory.TOURNAMENT,
        "sponsor":     RevenueCategory.SPONSORSHIP,
        "rental":      RevenueCategory.RENTAL,
        "food":        RevenueCategory.FOOD_BEVERAGE,
        "beverage":    RevenueCategory.FOOD_BEVERAGE,
        "retail":      RevenueCategory.RETAIL,
        "health":      RevenueCategory.HEALTH_WELLNESS,
        "youth":       RevenueCategory.YOUTH_CAMPS,
        "camp":        RevenueCategory.YOUTH_CAMPS,
        "parking":     RevenueCategory.PARKING,
        "grant":       RevenueCategory.GRANT,
        "donation":    RevenueCategory.DONATION,
    }

    count = 0
    for _, row in df.iterrows():
        raw_cat = safe_str(row.get("category", "rental")).lower()
        cat = next((v for k, v in CAT_MAP.items() if k in raw_cat), RevenueCategory.RENTAL)

        record = RevenueRecord(
            id=new_id(),
            date=safe_date(row.get("date")),
            category=cat,
            amount=Decimal(str(safe_float(row.get("amount", 0)))),
            source=safe_str(row.get("source")),
            notes=safe_str(row.get("notes")),
            entity="NXS Development LLC",
        )
        db.add(record)
        count += 1

    await db.commit()
    log.info(f"✅ Migrated {count} revenue records")

# ── Bookings ──────────────────────────────────────────────────────────────────

async def seed_bookings(db: AsyncSession):
    from models.domain import Booking, BookingStatus
    from sqlalchemy import select
    from models.domain import Member

    csv_path = DATA_DIR / "bookings.csv"
    if not csv_path.exists():
        log.warning(f"⚠️  {csv_path} not found — skipping bookings")
        return

    df = pd.read_csv(csv_path)
    log.info(f"Migrating {len(df)} bookings...")

    FACILITY_MAP = {
        1: "fac-large-dome",
        2: "fac-smaller-dome",
        3: "fac-soccer-a",
        4: "fac-soccer-b",
        5: "fac-hockey",
    }

    # Build member lookup: member_id int → DB member id
    result = await db.execute(select(Member))
    members = result.scalars().all()
    member_lookup = {i+1: m.id for i, m in enumerate(members)}

    count = 0
    for _, row in df.iterrows():
        orig_member_id = safe_int(row.get("member_id", 1))
        db_member_id = member_lookup.get(orig_member_id)
        if not db_member_id:
            continue

        fac_id_raw = safe_int(row.get("facility_id", 1))
        facility_id = FACILITY_MAP.get(fac_id_raw, "fac-large-dome")

        try:
            start_time = pd.to_datetime(row.get("time", "09:00")).time()
        except Exception:
            import time as time_mod
            start_time = time_mod.strptime("09:00", "%H:%M")

        revenue = safe_float(row.get("revenue", 0))
        booking = Booking(
            id=new_id(),
            member_id=db_member_id,
            facility_id=facility_id,
            sport_type=safe_str(row.get("sport_type", "Multi")),
            booking_date=safe_date(row.get("date")),
            start_time=start_time,
            duration_mins=safe_int(row.get("duration", 60)),
            status=BookingStatus.COMPLETED,
            base_rate=Decimal(str(revenue)),
            final_price=Decimal(str(revenue)),
        )
        db.add(booking)
        count += 1

    await db.commit()
    log.info(f"✅ Migrated {count} bookings")

# ── Grants (from donor_data.csv and manual entries) ───────────────────────────

async def seed_grants(db: AsyncSession):
    from models.domain import Grant, GrantStatus

    grants = [
        Grant(id=new_id(), name="MN DNR Trails Program",           funder="MN DNR",    requires_nonprofit=True,  amount_requested=Decimal("250000"), deadline=date(2025,6,1),  status=GrantStatus.SUBMITTED,  ai_match_score=0.91),
        Grant(id=new_id(), name="USDA Community Facilities",        funder="USDA RD",   requires_nonprofit=True,  amount_requested=Decimal("500000"), deadline=date(2025,7,15), status=GrantStatus.DRAFTING,   ai_match_score=0.88),
        Grant(id=new_id(), name="CDBG Sport & Recreation",          funder="HUD/City",  requires_nonprofit=True,  amount_requested=Decimal("200000"), amount_awarded=Decimal("200000"), deadline=date(2025,3,1), status=GrantStatus.AWARDED, ai_match_score=0.95),
        Grant(id=new_id(), name="MN DEED Workforce Development",    funder="MN DEED",   requires_nonprofit=True,  amount_requested=Decimal("150000"), deadline=date(2025,8,1),  status=GrantStatus.IDENTIFIED, ai_match_score=0.79),
        Grant(id=new_id(), name="AmeriCorps Community Impact",      funder="AmeriCorps",requires_nonprofit=True,  amount_requested=Decimal("85000"),  deadline=date(2025,9,1),  status=GrantStatus.IDENTIFIED, ai_match_score=0.82),
        Grant(id=new_id(), name="EDA Public Works Grant",           funder="US EDA",    requires_nonprofit=False, amount_requested=Decimal("750000"), deadline=date(2025,10,15),status=GrantStatus.IDENTIFIED, ai_match_score=0.74),
        Grant(id=new_id(), name="IRRRB Recreation Infrastructure",  funder="IRRRB",     requires_nonprofit=False, amount_requested=Decimal("300000"), deadline=date(2025,5,30), status=GrantStatus.UNDER_REVIEW,ai_match_score=0.86),
        Grant(id=new_id(), name="AVRI Community Investment Fund",   funder="AVRI",      requires_nonprofit=False, amount_requested=Decimal("30000000"),deadline=date(2025,6,30),status=GrantStatus.DRAFTING,  ai_match_score=0.97, notes="Primary public funding tranche — conduit issuer, tax-exempt revenue bonds ~4.75%, 30-year"),
    ]
    for g in grants:
        db.add(g)
    await db.commit()
    log.info(f"✅ Seeded {len(grants)} grants")

# ── Main ──────────────────────────────────────────────────────────────────────

async def run_migration():
    log.info("=" * 60)
    log.info("SportAI Suite — Database Migration")
    log.info("NXS National Complex · 704 Kirkus St, Proctor, MN")
    log.info("ISG Engineering Project #24688001 · April 2026")
    log.info("=" * 60)

    # Ensure data dir exists
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    async with AsyncSessionLocal() as db:
        try:
            await seed_facilities(db)
            await seed_members(db)
            await seed_sponsors(db)
            await seed_events(db)
            await seed_revenue(db)
            await seed_bookings(db)
            await seed_grants(db)
            log.info("=" * 60)
            log.info("✅ Migration complete — all tables seeded")
            log.info("Next: uvicorn main:app --reload")
            log.info("=" * 60)
        except Exception as e:
            log.error(f"❌ Migration failed: {e}")
            await db.rollback()
            raise

if __name__ == "__main__":
    # Add backend to path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    asyncio.run(run_migration())
