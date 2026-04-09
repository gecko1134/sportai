# SportAI Suite — Production Deployment Guide

## Architecture

```
┌─────────────────────────────────────────────────────┐
│  Vercel (Next.js frontend)                          │
│  https://app.sportaisuite.com                       │
│  - Public pricing page (/pricing)                   │
│  - Signup flow (/signup)                            │
│  - Full dashboard (/dashboard, /bookings, etc.)     │
│  - Settings (/settings/billing, /settings/api-keys) │
└─────────────────────┬───────────────────────────────┘
                      │ HTTPS API calls
┌─────────────────────▼───────────────────────────────┐
│  Railway (FastAPI backend)                          │
│  https://api.sportaisuite.com                       │
│  - All /api/* routes                                │
│  - Stripe webhooks (/api/saas/webhook/stripe)       │
│  - 4 Gunicorn workers                               │
└─────────────────────┬───────────────────────────────┘
                      │
       ┌──────────────┴──────────────┐
       ▼                             ▼
┌──────────────┐           ┌──────────────────┐
│  Railway     │           │  Anthropic API   │
│  PostgreSQL  │           │  (Claude AI)     │
│  (database)  │           │                  │
└──────────────┘           └──────────────────┘
```

---

## Step 1: Stripe Setup (do this first)

### 1a. Create Stripe account
- Go to https://dashboard.stripe.com
- Verify your business

### 1b. Create Products & Prices

In Stripe Dashboard → Products → Add product:

**Starter ($299/mo)**
- Name: SportAI Suite — Starter
- Price: $299/month recurring
- Copy the `price_XXXX` ID → paste into `STRIPE_PRICE_STARTER_MONTHLY` in .env

**Professional ($599/mo)**
- Name: SportAI Suite — Professional
- Price: $599/month recurring
- Copy the `price_XXXX` ID → paste into `STRIPE_PRICE_PROFESSIONAL_MONTHLY`

**Enterprise ($1,499/mo)**
- Name: SportAI Suite — Enterprise
- Price: $1,499/month recurring
- Copy the `price_XXXX` ID → paste into `STRIPE_PRICE_ENTERPRISE_MONTHLY`

Do the same for annual pricing (Starter $249, Professional $499, Enterprise $1,249).

### 1c. Get API Keys
Dashboard → Developers → API Keys:
- `sk_live_XXXX` → `STRIPE_SECRET_KEY`
- `pk_live_XXXX` → `STRIPE_PUBLISHABLE_KEY`

### 1d. Create Webhook
Dashboard → Developers → Webhooks → Add endpoint:
- URL: `https://api.sportaisuite.com/api/saas/webhook/stripe`
- Events to listen for:
  - `customer.subscription.created`
  - `customer.subscription.updated`
  - `customer.subscription.deleted`
  - `invoice.paid`
  - `invoice.payment_failed`
- Copy signing secret → `STRIPE_WEBHOOK_SECRET`

---

## Step 2: Railway (FastAPI Backend)

### 2a. Create Railway account
https://railway.app — connect your GitHub

### 2b. Deploy from repo
```bash
# From the sportai/ directory:
railway login
railway init        # creates new project
railway link        # links to project
railway up          # deploys
```

### 2c. Add PostgreSQL
Railway dashboard → New → Database → PostgreSQL
- Copy the `DATABASE_URL` from Railway Variables

### 2d. Set environment variables
Railway dashboard → Your service → Variables → Add all from .env.example

### 2e. Run migrations
```bash
railway run alembic upgrade head
```

### 2f. Create superadmin
```bash
railway run python scripts/create_superadmin.py
```

### 2g. Custom domain (optional)
Railway dashboard → Settings → Domains → Add domain
- Set `api.sportaisuite.com` → Railway service

---

## Step 3: Vercel (Next.js Frontend)

### 3a. Install Vercel CLI
```bash
npm install -g vercel
```

### 3b. Deploy
```bash
cd sportai/frontend
vercel --prod
```

### 3c. Set environment variables
Vercel dashboard → Your project → Settings → Environment Variables:

```
NEXT_PUBLIC_API_URL = https://api.sportaisuite.com
NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY = pk_live_XXXX
NEXT_PUBLIC_APP_NAME = SportAI Suite
NEXT_PUBLIC_APP_URL = https://app.sportaisuite.com
```

### 3d. Custom domain
Vercel dashboard → Domains → Add `app.sportaisuite.com`
Update your DNS to point to Vercel.

---

## Step 4: Update CORS

In Railway Variables, update `ALLOWED_ORIGINS`:
```
ALLOWED_ORIGINS=http://localhost:3000,https://app.sportaisuite.com,https://sportaisuite.com
```

---

## Step 5: Update Stripe Price IDs in code

Edit `sportai/backend/routers/saas.py` — find the `PLANS` dict and fill in:
```python
"stripe_price_monthly": "price_XXXX",   # from Stripe
"stripe_price_annual":  "price_XXXX",
```

Redeploy: `railway up`

---

## Step 6: Seed the platform (first deploy only)

```bash
# Seed NXS entities (your own internal tenant)
curl -X POST https://api.sportaisuite.com/api/org/entities/seed \
  -H "Authorization: Bearer YOUR_SUPERADMIN_TOKEN"

# Seed NGP development projects
curl -X POST https://api.sportaisuite.com/api/org/development/seed \
  -H "Authorization: Bearer YOUR_SUPERADMIN_TOKEN"

# Seed NXS court surfaces
curl -X POST https://api.sportaisuite.com/api/court-turf/surfaces/seed \
  -H "Authorization: Bearer YOUR_SUPERADMIN_TOKEN"

# Seed LPF programs
curl -X GET https://api.sportaisuite.com/api/foundation/programs/seed \
  -H "Authorization: Bearer YOUR_SUPERADMIN_TOKEN"

# Seed LPF board
curl -X POST https://api.sportaisuite.com/api/board-ai/seed-lpf-board \
  -H "Authorization: Bearer YOUR_SUPERADMIN_TOKEN"
```

---

## Pricing Strategy Options

### A. SaaS Subscriptions (as built)
Monthly recurring: $299 / $599 / $1,499/mo
Annual discount: 2 months free (~17% off)

### B. Per-Seat Pricing
Staff seats: $49/seat/mo (min 3 seats)
Member access: included

### C. Usage-Based Hybrid
Base: $199/mo + $0.10 per AI call over 500

### D. One-Time License
Perpetual license: $8,000-$25,000 one-time
Annual support & updates: 20% of license fee

---

## Revenue Model Summary

If you sell to 10 facilities at Professional ($599/mo):
  Monthly: $5,990
  Annual:  $71,880

If you sell to 50 facilities at mixed tiers:
  20 × Starter    $299 = $5,980/mo
  25 × Professional $599 = $14,975/mo
  5  × Enterprise $1,499 = $7,495/mo
  Total MRR:  $28,450/mo
  Annual ARR: $341,400

White-label option: Charge $2,000/mo extra for custom branding
One-time setup fee: $2,000–$5,000 per customer

---

## Key URLs After Deployment

| URL | Purpose |
|-----|---------|
| https://app.sportaisuite.com | SaaS dashboard |
| https://app.sportaisuite.com/pricing | Public pricing page |
| https://app.sportaisuite.com/signup | Signup flow |
| https://api.sportaisuite.com/docs | FastAPI interactive docs |
| https://api.sportaisuite.com/api/saas/pricing | Pricing API (public) |
| https://dashboard.railway.app | Backend management |
| https://vercel.com/dashboard | Frontend management |
| https://dashboard.stripe.com | Billing management |

