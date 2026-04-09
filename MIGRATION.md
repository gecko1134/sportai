# SportAI Suite v2 — Migration Guide
## Streamlit → FastAPI + Next.js

---

## Architecture Overview

```
Before:
  Browser → Streamlit (Python, single process, no real auth, no mobile)

After:
  Browser/Mobile → Next.js (React) → FastAPI → PostgreSQL + Redis
                                    ↘ Anthropic API (Claude)
                                    ↘ Stripe
                                    ↘ All existing Python AI modules (unchanged)
```

---

## What Moves Where

### Existing Python modules → FastAPI routers

Every Python module from the Streamlit platform maps to a FastAPI endpoint.
**The logic doesn't change — only the interface does.**

| Existing Module | FastAPI Router | Endpoint |
|----------------|---------------|----------|
| `dynamic_pricing_tool.py` | `routers/bookings.py` | `POST /api/bookings/price` |
| `ai_event_overbooking_predictor.py` | `routers/bookings.py` | Built into booking create |
| `ai_waitlist_optimizer.py` | `routers/bookings.py` | Waitlist auto-promote on cancel |
| `churn_prediction.py` | `routers/ai_engine.py` | `GET /api/ai/churn/{member_id}` |
| `demand_forecasting.py` | `routers/ai_engine.py` | `POST /api/ai/demand-forecast` |
| `sponsor_renewal_predictor.py` | `routers/ai_engine.py` | `GET /api/ai/sponsor-renewal/{id}` |
| `grant_match_ai.py` | `routers/ai_engine.py` | `POST /api/ai/grant-match` |
| `ai_revenue_maximizer.py` | `routers/ai_engine.py` | `GET /api/ai/revenue-insights` |
| `ai_facility_chat.py` | `routers/ai_engine.py` | `GET /api/ai/facility-chat` |
| `sponsorship_roi_tracker.py` | `routers/sponsors.py` | `GET /api/sponsors/{id}/roi` |
| `donor_retention_ai.py` | `routers/grants.py` | `GET /api/grants/donor-insights` |
| `real_time_space_utilization_visualizer.py` | `routers/facilities.py` | `GET /api/facilities/utilization` |
| All 150+ other modules | Respective domain routers | Implement as needed |

### CSV data files → PostgreSQL tables

| CSV File | DB Table | Model |
|----------|---------|-------|
| `bookings.csv` | `bookings` | `models/domain.py: Booking` |
| `members.csv` | `members` | `models/domain.py: Member` |
| `sponsors.csv` | `sponsors` | `models/domain.py: Sponsor` |
| `events.csv` | `events` | `models/domain.py: Event` |
| `revenue.csv` | `revenue` | `models/domain.py: RevenueRecord` |
| `donor_data.csv` | `donors` | Add to `models/domain.py` |

### CSV compatibility bridge

During migration, existing AI modules still read from CSV.
Use `services/csv_bridge.py` to serve current CSV data while DB populates:

```python
# services/csv_bridge.py
import pandas as pd
from pathlib import Path

DATA_DIR = Path("data/csv")

def get_bookings_df():
    """Used by any AI module that still imports from CSV during migration."""
    return pd.read_csv(DATA_DIR / "bookings.csv")

def get_members_df():
    return pd.read_csv(DATA_DIR / "members.csv")
```

---

## Step-by-Step Migration

### Phase 1: Environment Setup (Day 1)

```bash
# 1. Clone / create project structure
git init sportai-v2
cd sportai-v2

# 2. Copy existing Python modules into backend/services/
cp -r /path/to/existing/modules/* backend/services/

# 3. Set up environment
cp .env.example .env
# Fill in: DATABASE_URL, SECRET_KEY, ANTHROPIC_API_KEY, STRIPE_*

# 4. Start infrastructure
docker compose -f infra/docker-compose.yml up -d db redis

# 5. Run migrations
cd backend
pip install -r requirements.txt
alembic upgrade head

# 6. Start API
uvicorn main:app --reload
# → http://localhost:8000/api/docs
```

### Phase 2: Data Migration (Day 2)

```python
# scripts/migrate_csv.py
# Run once to seed PostgreSQL from existing CSV files

import asyncio
import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession
from core.database import AsyncSessionLocal
from models.domain import Member, Booking, Sponsor, RevenueRecord

async def migrate():
    async with AsyncSessionLocal() as db:
        # Members
        df = pd.read_csv("data/members.csv")
        for _, row in df.iterrows():
            db.add(Member(
                first_name=row["name"].split()[0],
                last_name=row["name"].split()[-1],
                email=row.get("email", f"member{row['member_id']}@nxs.com"),
                tier=row.get("tier", "community"),
                join_date=row["join_date"],
                is_active=row.get("status") == "active",
                lifetime_value=row.get("donation_total", 0),
                user_id=f"legacy-{row['member_id']}",
            ))
        await db.commit()
        print("✅ Members migrated")

        # Bookings
        df = pd.read_csv("data/bookings.csv")
        for _, row in df.iterrows():
            db.add(Booking(
                member_id=f"legacy-{row['member_id']}",
                facility_id=f"fac-{row['facility_id']}",
                sport_type=row["sport_type"],
                booking_date=row["date"],
                start_time=row["time"],
                duration_mins=row["duration"],
                status="completed",
                base_rate=row["revenue"],
                final_price=row["revenue"],
            ))
        await db.commit()
        print("✅ Bookings migrated")

asyncio.run(migrate())
```

### Phase 3: Frontend (Days 3–7)

```bash
cd frontend
npm install
npm run dev
# → http://localhost:3000
```

Pages already built:
- `/login` — JWT auth, role routing
- `/dashboard` — admin/staff/investor stats, revenue charts, AI insights
- `/bookings` — 4-step booking flow with dynamic pricing
- `/members` — member portal with churn AI, health programs

Pages to build next (stubs ready):
- `/sponsors` — sponsor portal, CLO dashboard, attribution reports
- `/financials` — DSCR, 5-year projections, investor view
- `/events` — tournament scheduler, capacity optimizer
- `/facilities` — real-time utilization, maintenance predictor
- `/grants` — AI grant matcher, Foundation pipeline
- `/ai` — AI engine control panel, model insights
- `/admin` — user management, platform config

### Phase 4: Decommission Streamlit (Day 14+)

Once all pages are live and data is in PostgreSQL:

1. Export remaining CSVs as final backup
2. Point Streamlit users to new URL
3. Keep Streamlit running in read-only mode for 30 days as fallback
4. Shut down Streamlit process

---

## Role Access Matrix

| Feature | Public | Member | Sponsor | Investor | Staff | Admin |
|---------|--------|--------|---------|---------|-------|-------|
| Public schedule | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Book facility | — | ✅ | — | — | ✅ | ✅ |
| Member profile | — | ✅ | — | — | ✅ | ✅ |
| Sponsor portal | — | — | ✅ | — | ✅ | ✅ |
| Financials/DSCR | — | — | — | ✅ | — | ✅ |
| Event management | — | — | — | — | ✅ | ✅ |
| Facility ops | — | — | — | — | ✅ | ✅ |
| AI engine | — | — | — | — | ✅ | ✅ |
| User management | — | — | — | — | — | ✅ |

---

## Key Improvements Over Streamlit

| Dimension | Streamlit | FastAPI + Next.js |
|-----------|-----------|-------------------|
| Mobile support | ❌ None | ✅ Fully responsive |
| Multi-user auth | ❌ Flat secrets.json | ✅ JWT, 6 role tiers |
| Real-time updates | ❌ Full page reload | ✅ React Query, WebSocket |
| Embeddable | ❌ Cannot embed | ✅ Embeds in WordPress/any site |
| White-label (SportAI licensing) | ❌ Streamlit branding | ✅ Fully branded |
| Performance | ❌ Reruns entire script | ✅ API responses <100ms |
| Database | ❌ SQLite/CSV | ✅ PostgreSQL, async |
| Scalability | ❌ Single process | ✅ Multiple workers, Redis |
| Offline/PWA | ❌ | ✅ Can add service worker |

---

## Environment Variables (.env)

```bash
# Database
DATABASE_URL=postgresql+asyncpg://sportai:PASSWORD@localhost:5432/sportai
DB_PASSWORD=your-secure-password

# Auth
SECRET_KEY=your-256-bit-random-secret

# AI
ANTHROPIC_API_KEY=sk-ant-...
CLAUDE_MODEL=claude-sonnet-4-20250514

# Payments
STRIPE_SECRET_KEY=sk_live_...
STRIPE_PUBLISHABLE_KEY=pk_live_...
STRIPE_WEBHOOK_SECRET=whsec_...

# Notifications
SENDGRID_API_KEY=SG....
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_PHONE_NUMBER=+1...

# Frontend
NEXT_PUBLIC_API_URL=https://api.nxsnationalcomplex.com
NEXT_PUBLIC_STRIPE_PUB_KEY=pk_live_...

# Environment
ENVIRONMENT=production
```

---

## Facility Constants in Code

All facility specs are sourced from ISG Engineering Project #24688001 (April 2026).
They live in two places — keep them in sync:

1. **Backend**: `backend/core/config.py` — Python constants
2. **Frontend**: `frontend/types/index.ts` — TypeScript `NXS_CAMPUS` object

Any ISG plan update → update both files.
