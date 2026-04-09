"""
SportAI Suite — FastAPI Backend
NXS National Complex | 704 Kirkus Street, Proctor, MN
ISG Engineering Project #24688001
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from contextlib import asynccontextmanager
import logging

from core.config import settings
from core.database import init_db
from routers import (
    onboarding,
    tournament_scheduler,
    weather_ai,
    membership_ai,
    board_ai,
    court_turf_ai,
    replay_ai,
    foundation_ai,
    org_ai,
    waitlist_ai,
    revenue_ai,
    saas,
    websocket,
    auth,
    bookings,
    members,
    events,
    sponsors,
    financials,
    facilities,
    ai_engine,
    grants,
    staff,
    reports,
    webhooks,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    logger.info("SportAI starting — initializing database...")
    await init_db()
    logger.info("SportAI ready.")
    yield
    logger.info("SportAI shutting down.")


app = FastAPI(
    title="SportAI Suite Enterprise",
    description="NXS National Complex — Operations & Intelligence Platform",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# ── Middleware ────────────────────────────────────────────────────────────────
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
# Each router maps to one domain. All existing Python modules
# are imported as services within each router.
app.include_router(auth.router,        prefix="/api/auth",       tags=["Auth"])
app.include_router(bookings.router,    prefix="/api/bookings",   tags=["Bookings"])
app.include_router(members.router,     prefix="/api/members",    tags=["Members"])
app.include_router(events.router,      prefix="/api/events",     tags=["Events"])
app.include_router(sponsors.router,    prefix="/api/sponsors",   tags=["Sponsors"])
app.include_router(financials.router,  prefix="/api/financials", tags=["Financials"])
app.include_router(facilities.router,  prefix="/api/facilities", tags=["Facilities"])
app.include_router(ai_engine.router,   prefix="/api/ai",         tags=["AI Engine"])
app.include_router(grants.router,      prefix="/api/grants",     tags=["Grants"])
app.include_router(staff.router,       prefix="/api/staff",      tags=["Staff"])
app.include_router(reports.router,     prefix="/api/reports",    tags=["Reports"])
app.include_router(tournament_scheduler.router, prefix="/api/tournaments", tags=["Tournament Scheduler"])
app.include_router(weather_ai.router,       prefix="/api/weather",      tags=["Weather AI"])
app.include_router(membership_ai.router,    prefix="/api/membership-ai", tags=["Membership AI"])
app.include_router(board_ai.router,         prefix="/api/board-ai",      tags=["Board AI"])
app.include_router(court_turf_ai.router,    prefix="/api/court-turf",    tags=["Court & Turf AI"])
app.include_router(replay_ai.router,        prefix="/api/replay-ai",     tags=["Replay AI"])
app.include_router(foundation_ai.router,    prefix="/api/foundation",    tags=["Foundation AI"])
app.include_router(org_ai.router,           prefix="/api/org",           tags=["Org & Business Plan AI"])
app.include_router(waitlist_ai.router,      prefix="/api/waitlist",      tags=["Waitlist AI"])
app.include_router(revenue_ai.router,       prefix="/api/revenue-ai",    tags=["Revenue AI Maximizer"])
app.include_router(onboarding.router,       prefix="/api/onboarding",    tags=["Onboarding"])
app.include_router(saas.router,             prefix="/api/saas",          tags=["SaaS Platform"])
app.include_router(webhooks.router,    prefix="/api/webhooks",   tags=["Webhooks"])


@app.get("/api/health")
async def health():
    return {"status": "ok", "platform": "SportAI Suite Enterprise v2.0"}
