"use client"

import { useState } from "react"
import {
  BookOpen, Zap, Code, Server, LayoutDashboard, Trophy, Users, Brain,
  Cloud, Shield, Grid, Film, Heart, Network, ListOrdered, DollarSign,
  ChevronRight, Terminal, Copy, Check, ExternalLink, Search
} from "lucide-react"
import { cn } from "@/lib/utils"

// ─── Nav Structure ────────────────────────────────────────────────────────────

const SECTIONS = [
  {
    id: "getting-started", label: "Getting Started", icon: Zap,
    children: ["overview", "quick-start", "deployment", "environment-vars"],
  },
  {
    id: "ai-modules", label: "AI Modules", icon: Brain,
    children: ["tournament-ai", "membership-ai", "court-turf-ai", "waitlist-ai", "revenue-ai", "weather-ai", "board-ai", "foundation-ai", "replay-ai"],
  },
  {
    id: "api-reference", label: "API Reference", icon: Code,
    children: ["auth", "bookings", "members", "events", "tournaments", "waitlist", "revenue-ai-api", "saas-api"],
  },
  {
    id: "saas-licensing", label: "SaaS & Licensing", icon: Shield,
    children: ["plans", "onboarding", "multi-tenancy", "white-label", "api-keys"],
  },
  {
    id: "deployment", label: "Deployment", icon: Server,
    children: ["railway-backend", "vercel-frontend", "postgres-setup", "stripe-setup", "migrations"],
  },
]

const LABELS: Record<string, string> = {
  "overview": "Platform Overview", "quick-start": "Quick Start", "deployment": "Deployment Guide",
  "environment-vars": "Environment Variables", "tournament-ai": "Tournament Scheduler AI",
  "membership-ai": "Membership AI", "court-turf-ai": "Court & Turf AI", "waitlist-ai": "Waitlist AI Engine",
  "revenue-ai": "Revenue Maximizer AI", "weather-ai": "Weather AI", "board-ai": "Board AI",
  "foundation-ai": "Foundation AI (LPF)", "replay-ai": "Replay Store AI",
  "auth": "Auth Endpoints", "bookings": "Bookings", "members": "Members",
  "events": "Events", "tournaments": "Tournaments", "waitlist": "Waitlist",
  "revenue-ai-api": "Revenue AI API", "saas-api": "SaaS & Tenants",
  "plans": "Pricing Plans", "onboarding": "Onboarding Flow", "multi-tenancy": "Multi-Tenancy",
  "white-label": "White-Label Config", "api-keys": "API Keys",
  "railway-backend": "Railway (Backend)", "vercel-frontend": "Vercel (Frontend)",
  "postgres-setup": "PostgreSQL Setup", "stripe-setup": "Stripe Setup", "migrations": "Alembic Migrations",
}

// ─── Code Block ───────────────────────────────────────────────────────────────

function Code({ code, lang = "bash" }: { code: string; lang?: string }) {
  const [copied, setCopied] = useState(false)
  const copy = () => { navigator.clipboard.writeText(code); setCopied(true); setTimeout(() => setCopied(false), 2000) }
  return (
    <div className="relative group my-3">
      <div className="flex items-center justify-between px-4 py-1.5 bg-navy-800 rounded-t-lg border border-surface-border border-b-0">
        <span className="text-[10px] font-mono text-surface-muted uppercase tracking-wider">{lang}</span>
        <button onClick={copy} className="text-surface-muted hover:text-white transition-colors">
          {copied ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
        </button>
      </div>
      <pre className="bg-navy-900 rounded-b-lg border border-surface-border p-4 overflow-x-auto text-[12px] font-mono text-emerald-300 leading-relaxed">
        <code>{code}</code>
      </pre>
    </div>
  )
}

function Endpoint({ method, path, desc }: { method: string; path: string; desc: string }) {
  const colors: Record<string, string> = { GET: "text-blue-400 bg-blue-400/10", POST: "text-emerald-400 bg-emerald-400/10", DELETE: "text-red-400 bg-red-400/10", PATCH: "text-yellow-400 bg-yellow-400/10" }
  return (
    <div className="flex items-start gap-3 py-2.5 border-b border-surface-border last:border-0">
      <span className={cn("text-[10px] font-mono font-black px-2 py-0.5 rounded shrink-0 mt-0.5", colors[method] ?? "text-surface-muted bg-surface")}>{method}</span>
      <div className="flex-1 min-w-0">
        <code className="text-[12px] text-white font-mono">{path}</code>
        <p className="text-[11px] text-surface-muted mt-0.5">{desc}</p>
      </div>
    </div>
  )
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return <div className="mb-8"><h3 className="font-display text-xl text-white tracking-wide mb-4 pb-2 border-b border-surface-border">{title}</h3>{children}</div>
}

function Para({ children }: { children: React.ReactNode }) {
  return <p className="text-[13px] text-surface-muted leading-relaxed mb-3">{children}</p>
}

function Callout({ type = "info", children }: { type?: "info" | "warning" | "tip"; children: React.ReactNode }) {
  const config = { info: { cls: "border-blue-400/40 bg-blue-400/5 text-blue-300", icon: "ℹ️" }, warning: { cls: "border-yellow-400/40 bg-yellow-400/5 text-yellow-300", icon: "⚠️" }, tip: { cls: "border-gold/40 bg-gold/5 text-gold", icon: "💡" } }
  const c = config[type]
  return <div className={cn("flex gap-3 p-4 rounded-lg border text-[12px] leading-relaxed my-3", c.cls)}><span>{c.icon}</span><div>{children}</div></div>
}

// ─── Content Sections ─────────────────────────────────────────────────────────

const CONTENT: Record<string, React.ReactNode> = {
  "overview": (
    <div>
      <Section title="Platform Overview">
        <Para>SportAI Suite is a full-stack enterprise sports facility management and AI analytics platform. Built for NXS National Complex (Proctor, MN) and licensed to multi-sport facilities nationwide.</Para>
        <div className="grid grid-cols-3 gap-3 my-4">
          {[["9", "AI Modules"],["34", "Database Tables"],["10", "Alembic Migrations"],["28", "Frontend Pages"],["15K+", "Backend Lines"],["3", "SaaS Tiers"]].map(([v, l]) => (
            <div key={l} className="card p-4 text-center"><p className="font-display text-3xl text-gold">{v}</p><p className="section-label mt-1">{l}</p></div>
          ))}
        </div>
        <Para><strong className="text-white">Tech Stack:</strong> FastAPI + PostgreSQL + SQLAlchemy + Alembic (backend) · Next.js 14 + React Query + Tailwind CSS (frontend) · Anthropic Claude (AI) · Stripe (billing) · Railway (backend hosting) · Vercel (frontend hosting).</Para>
      </Section>
    </div>
  ),

  "quick-start": (
    <div>
      <Section title="Quick Start">
        <Para>Get SportAI running locally in under 10 minutes.</Para>
        <Code lang="bash" code={`git clone https://github.com/your-org/sportai.git
cd sportai`} />
        <p className="text-[12px] font-semibold text-white mb-1 mt-4">Backend</p>
        <Code lang="bash" code={`cd backend
pip install -r requirements.txt
cp .env.example .env          # Fill in your values
alembic upgrade head           # Run all 10 migrations
uvicorn main:app --reload      # http://localhost:8000/api/docs`} />
        <p className="text-[12px] font-semibold text-white mb-1 mt-4">Frontend</p>
        <Code lang="bash" code={`cd frontend
npm install
cp .env.example .env.local    # Set NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev                    # http://localhost:3000`} />
        <p className="text-[12px] font-semibold text-white mb-1 mt-4">Seed NXS data</p>
        <Code lang="bash" code={`curl -X POST http://localhost:8000/api/waitlist/seed-config
curl -X POST http://localhost:8000/api/board-ai/seed-lpf-board
curl http://localhost:8000/api/foundation/programs/seed
curl -X POST http://localhost:8000/api/court-turf/surfaces/seed`} />
      </Section>
    </div>
  ),

  "environment-vars": (
    <div>
      <Section title="Environment Variables">
        <Para>Copy <code className="text-gold">.env.example</code> to <code className="text-gold">.env</code> and fill in all required values before starting the backend.</Para>
        <Code lang="bash" code={`# Database
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/sportai

# Anthropic Claude
ANTHROPIC_API_KEY=sk-ant-...
CLAUDE_MODEL=claude-sonnet-4-20250514

# Auth (JWT)
SECRET_KEY=your-256-bit-random-secret
ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=30

# Stripe
STRIPE_SECRET_KEY=sk_live_...
STRIPE_WEBHOOK_SECRET=whsec_...
STRIPE_STARTER_PRICE_ID=price_...
STRIPE_PRO_PRICE_ID=price_...
STRIPE_ENTERPRISE_PRICE_ID=price_...

# CORS
ALLOWED_ORIGINS=https://your-app.vercel.app,http://localhost:3000`} />
        <Callout type="warning">Never commit your <strong>.env</strong> file. All secrets must be added to Railway/Vercel environment variables for production.</Callout>
      </Section>
    </div>
  ),

  "waitlist-ai": (
    <div>
      <Section title="Waitlist AI Engine">
        <Para>Priority-scored waitlist across 4 queue types (court, league, tournament, membership) with auto-fill orchestration, offer timers, and no-show handling.</Para>
        <Para><strong className="text-white">Priority Score Formula:</strong></Para>
        <Code lang="python" code={`score = tier_weight + wait_time_bonus - fairness_penalty + ai_random_factor

# Tier weights
Charter = 40  |  VIP = 30  |  Active = 20  |  Standard = 10

# Wait bonus: +3pts/hr, capped at 25
wait_time_bonus = min(25, hours_waited * 3)

# Fairness: penalizes recent wins
fairness_penalty = recent_wins_30d * 8

# AI noise: prevents gaming
ai_random_factor = uniform(0, 8)`} />
        <Para><strong className="text-white">Auto-Fill Workflow:</strong> Cancellation → recalculate all scores → offer #1 member → 15-min timer → accept/decline → cascade if declined.</Para>
        <div className="space-y-0.5">
          <Endpoint method="POST" path="/api/waitlist/join"              desc="Add member to priority queue" />
          <Endpoint method="POST" path="/api/waitlist/trigger-auto-fill" desc="Trigger cancellation → auto-offer flow" />
          <Endpoint method="POST" path="/api/waitlist/respond-offer"     desc="Accept or decline offer by token" />
          <Endpoint method="POST" path="/api/waitlist/no-show"           desc="Record no-show, auto-release slot" />
          <Endpoint method="GET"  path="/api/waitlist/queue/{type}"      desc="Live queue with stats (waiting, offered, fill rate)" />
          <Endpoint method="GET"  path="/api/waitlist/member/{id}"       desc="Member's active queues + positions" />
          <Endpoint method="GET"  path="/api/waitlist/analytics/fill-rate" desc="Fill rate by type" />
          <Endpoint method="DELETE" path="/api/waitlist/leave/{ref}"     desc="Leave a waitlist voluntarily" />
        </div>
        <Callout type="tip">Seed waitlist configs after first deploy: <code>POST /api/waitlist/seed-config</code></Callout>
      </Section>
    </div>
  ),

  "revenue-ai": (
    <div>
      <Section title="Revenue Maximizer AI">
        <Para>Aggregates all 7 revenue streams and applies Claude AI to generate forecasts, opportunity radar, rescue pricing, and executive narratives.</Para>
        <Para><strong className="text-white">Revenue Streams:</strong> Bookings · Memberships (MRR) · Tournaments · Sponsorships · Grants · Foundation/LPF · Replay Store</Para>
        <Para><strong className="text-white">Annual Target:</strong> $3.95M across all streams (configurable in <code className="text-gold">revenue_ai.py → ANNUAL_TARGETS</code>).</Para>
        <div className="space-y-0.5">
          <Endpoint method="GET"  path="/api/revenue-ai/dashboard"         desc="Full multi-stream revenue snapshot with AI boost factors" />
          <Endpoint method="GET"  path="/api/revenue-ai/forecast"           desc="7/30/90-day AI projection with seasonal modeling" />
          <Endpoint method="GET"  path="/api/revenue-ai/opportunity-radar"  desc="Top revenue opportunities ranked by dollar potential" />
          <Endpoint method="POST" path="/api/revenue-ai/rescue-pricing"     desc="Identify underperforming slots + auto-discount suggestions" />
          <Endpoint method="GET"  path="/api/revenue-ai/executive-summary"  desc="Claude AI 4-paragraph leadership narrative" />
          <Endpoint method="GET"  path="/api/revenue-ai/roi-by-module"      desc="ROI per AI module (revenue lift vs. cost)" />
          <Endpoint method="GET"  path="/api/revenue-ai/leakage-report"     desc="Cancellation + no-show + dead slot quantification" />
          <Endpoint method="POST" path="/api/revenue-ai/scenario"           desc="What-if modeling (membership growth, tournament count, etc.)" />
          <Endpoint method="POST" path="/api/revenue-ai/optimize-slot"      desc="Claude recommendation for a specific time slot" />
          <Endpoint method="GET"  path="/api/revenue-ai/kpi-targets"        desc="On-track / at-risk / behind per stream" />
          <Endpoint method="POST" path="/api/revenue-ai/snapshot"           desc="Save revenue snapshot for trend tracking" />
        </div>
      </Section>
    </div>
  ),

  "plans": (
    <div>
      <Section title="Pricing Plans">
        <Para>Three SaaS tiers — all on a 14-day free trial with no credit card required.</Para>
        <div className="space-y-3 my-4">
          {[
            { name: "Starter",      price: "$299/mo", annual: "$249/mo", facilities: "1", modules: "5 core AI modules", users: "5",        calls: "500 AI calls/mo",       support: "Email" },
            { name: "Professional", price: "$599/mo", annual: "$499/mo", facilities: "5", modules: "All 9 AI modules",  users: "20",       calls: "2,000 AI calls/mo",     support: "Priority email + chat" },
            { name: "Enterprise",   price: "$1,499/mo", annual: "$1,249/mo", facilities: "Unlimited", modules: "All + white-label", users: "Unlimited", calls: "Unlimited", support: "Dedicated CSM + SLA" },
          ].map(p => (
            <div key={p.name} className="card p-4">
              <div className="flex items-center justify-between mb-3">
                <p className="font-semibold text-white">{p.name}</p>
                <div className="text-right"><p className="text-gold font-bold">{p.price}</p><p className="text-[10px] text-surface-muted">{p.annual} billed annually</p></div>
              </div>
              <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-[11px]">
                {[["Facilities", p.facilities],["AI Modules", p.modules],["Team Members", p.users],["AI Quota", p.calls],["Support", p.support]].map(([k, v]) => (
                  <div key={k} className="flex justify-between py-0.5 border-b border-surface-border/50"><span className="text-surface-muted">{k}</span><span className="text-white font-medium">{v}</span></div>
                ))}
              </div>
            </div>
          ))}
        </div>
        <Callout type="tip">NXS National Complex (Nexus Domes Inc.) operates on a custom partner rate as the platform's anchor customer and living proof-of-concept.</Callout>
      </Section>
    </div>
  ),

  "onboarding": (
    <div>
      <Section title="Onboarding Flow">
        <Para>New tenants complete a 6-step wizard after signup. Each step is persisted server-side so it can be resumed.</Para>
        <Code lang="bash" code={`Step 1: Organization Info    → POST /api/onboarding/organization
Step 2: Facility & Surfaces  → POST /api/onboarding/facilities
Step 3: Staff Invitations    → POST /api/onboarding/staff
Step 4: AI Module Selection  → POST /api/onboarding/modules
Step 5: Plan & Billing       → POST /api/onboarding/complete
Step 6: Go Live              → Redirects to /dashboard`} />
        <Para>After completing, the <strong className="text-white">post-launch checklist</strong> guides the admin through their first 30 days.</Para>
        <Endpoint method="GET"  path="/api/onboarding/status"       desc="Current step + completion flags per tenant" />
        <Endpoint method="POST" path="/api/onboarding/organization"  desc="Save org info (step 1)" />
        <Endpoint method="POST" path="/api/onboarding/facilities"    desc="Save surface config (step 2)" />
        <Endpoint method="POST" path="/api/onboarding/staff"         desc="Send staff invites (step 3)" />
        <Endpoint method="POST" path="/api/onboarding/modules"       desc="Select AI modules (step 4)" />
        <Endpoint method="POST" path="/api/onboarding/complete"      desc="Accept TOS + go live (step 5+6)" />
        <Endpoint method="GET"  path="/api/onboarding/checklist"     desc="12-item post-launch checklist" />
      </Section>
    </div>
  ),

  "railway-backend": (
    <div>
      <Section title="Railway (Backend Deployment)">
        <Para>SportAI's FastAPI backend deploys to Railway. A <code className="text-gold">railway.toml</code> and <code className="text-gold">Procfile</code> are included in the repo.</Para>
        <Code lang="bash" code={`# Install Railway CLI
npm install -g @railway/cli

# Login + link project
railway login
railway link

# Set environment variables
railway variables set DATABASE_URL=postgresql+asyncpg://...
railway variables set ANTHROPIC_API_KEY=sk-ant-...
railway variables set SECRET_KEY=...
railway variables set STRIPE_SECRET_KEY=sk_live_...

# Deploy
railway up

# Run migrations on Railway
railway run alembic upgrade head

# Seed NXS data
railway run python -c "import asyncio; from scripts.seed import seed_all; asyncio.run(seed_all())"`} />
        <Callout type="tip">Railway auto-provisions a PostgreSQL database. Copy the <code>DATABASE_URL</code> from the Railway dashboard into your environment variables.</Callout>
      </Section>
    </div>
  ),

  "vercel-frontend": (
    <div>
      <Section title="Vercel (Frontend Deployment)">
        <Para>The Next.js frontend deploys to Vercel. A <code className="text-gold">vercel.json</code> is included. Push to GitHub and Vercel auto-deploys on every commit.</Para>
        <Code lang="bash" code={`# Install Vercel CLI
npm install -g vercel

# Link + deploy
cd frontend
vercel --prod

# Or connect GitHub repo in Vercel dashboard:
# 1. Import repository
# 2. Set root directory to: sportai/frontend
# 3. Add environment variable:
#    NEXT_PUBLIC_API_URL = https://your-backend.railway.app`} />
        <Para>Once deployed, your app is live at <code className="text-gold">https://your-app.vercel.app</code>.</Para>
        <Para>The <code className="text-gold">/waitlist</code>, <code className="text-gold">/revenue-ai</code>, <code className="text-gold">/onboarding</code>, and <code className="text-gold">/docs</code> pages are all included in v14+.</Para>
      </Section>
    </div>
  ),

  "migrations": (
    <div>
      <Section title="Alembic Migrations">
        <Para>SportAI uses Alembic for database migrations. All 10 migrations run in order — never skip one.</Para>
        <Code lang="bash" code={`# Run all pending migrations
alembic upgrade head

# Check current state
alembic current

# Migration history
alembic history

# Roll back one migration
alembic downgrade -1`} />
        <div className="space-y-1 my-3">
          {["001_initial — Core domain tables (facilities, members, bookings, events, sponsors, revenue, grants)",
            "002_tournaments — Tournament, teams, games tables",
            "003_board — Board directors, committees, meetings, resolutions",
            "004_court_surfaces — Court surfaces, blocks, scholarship applications",
            "005_foundation — LPF programs, donors, contributions",
            "006_org_structure — Org entities, business plans, strategic initiatives",
            "007_saas_multitenant — Tenants, Stripe subscriptions, API keys",
            "008_waitlist_engine — Waitlist queue, offers, events, no-show records, config",
            "009_revenue_ai — Revenue snapshots, optimization log, pricing alerts",
            "010_onboarding — Onboarding sessions, surfaces, invites",
          ].map((m, i) => (
            <div key={i} className="flex gap-3 text-[11px] py-1 border-b border-surface-border/50">
              <code className="text-gold shrink-0">0{i+1}{i >= 9 ? "" : ""}0_</code>
              <span className="text-surface-muted">{m.split(" — ")[0].replace(/^\d+_/, "")} — <span className="text-white">{m.split(" — ")[1]}</span></span>
            </div>
          ))}
        </div>
      </Section>
    </div>
  ),
}

// Default content for sections without detailed docs yet
const defaultContent = (id: string) => (
  <div>
    <Section title={LABELS[id] ?? id}>
      <Para>Documentation for this section is being expanded. Check the <code className="text-gold">/api/docs</code> Swagger UI for full endpoint details, or see the relevant router file in <code className="text-gold">backend/routers/</code>.</Para>
      <Callout type="info">All endpoints are documented interactively at <strong>{`http://localhost:8000/api/docs`}</strong></Callout>
    </Section>
  </div>
)

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function DocsPage() {
  const [activeSection, setActiveSection] = useState("overview")
  const [expanded, setExpanded] = useState<Set<string>>(new Set(["getting-started"]))
  const [search, setSearch] = useState("")

  const toggleExpand = (id: string) => setExpanded(e => { const n = new Set(e); n.has(id) ? n.delete(id) : n.add(id); return n })

  const content = CONTENT[activeSection] ?? defaultContent(activeSection)

  return (
    <div className="flex h-[calc(100vh-0px)]">

      {/* Sidebar */}
      <aside className="w-64 border-r border-surface-border flex flex-col bg-navy shrink-0 overflow-hidden">
        <div className="p-4 border-b border-surface-border">
          <div className="flex items-center gap-2 mb-3">
            <BookOpen size={16} className="text-gold" />
            <span className="font-display text-lg text-white tracking-wide">Docs</span>
          </div>
          <div className="relative">
            <Search size={12} className="absolute left-3 top-1/2 -translate-y-1/2 text-surface-muted" />
            <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search docs…" className="input pl-8 text-xs py-2" />
          </div>
        </div>
        <nav className="flex-1 overflow-y-auto p-3 space-y-1">
          {SECTIONS.map(section => (
            <div key={section.id}>
              <button onClick={() => toggleExpand(section.id)}
                className="w-full flex items-center gap-2 px-2 py-2 rounded text-sm font-semibold text-surface-muted hover:text-white hover:bg-surface transition-colors">
                <section.icon size={14} />
                <span className="flex-1 text-left">{section.label}</span>
                <ChevronRight size={12} className={cn("transition-transform", expanded.has(section.id) && "rotate-90")} />
              </button>
              {expanded.has(section.id) && (
                <div className="ml-4 border-l border-surface-border pl-3 space-y-0.5 mt-0.5">
                  {section.children
                    .filter(c => !search || LABELS[c]?.toLowerCase().includes(search.toLowerCase()))
                    .map(child => (
                      <button key={child} onClick={() => setActiveSection(child)}
                        className={cn("w-full text-left px-2 py-1.5 rounded text-[11px] font-medium transition-colors",
                          activeSection === child ? "text-white bg-gold/10 border-l-2 border-gold -ml-[3px] pl-[11px]" : "text-surface-muted hover:text-white hover:bg-surface")}>
                        {LABELS[child] ?? child}
                      </button>
                    ))}
                </div>
              )}
            </div>
          ))}
        </nav>
        <div className="p-4 border-t border-surface-border">
          <a href="/api/docs" target="_blank" className="flex items-center gap-2 text-[11px] text-surface-muted hover:text-gold transition-colors">
            <Terminal size={11} /> Swagger UI <ExternalLink size={10} />
          </a>
        </div>
      </aside>

      {/* Content */}
      <main className="flex-1 overflow-y-auto">
        <div className="max-w-3xl mx-auto p-8">
          <div className="flex items-center gap-2 text-[11px] text-surface-muted mb-6">
            <BookOpen size={11} />
            <span>Docs</span>
            <ChevronRight size={10} />
            <span className="text-white">{LABELS[activeSection] ?? activeSection}</span>
          </div>
          {content}
          <div className="mt-12 pt-6 border-t border-surface-border flex items-center justify-between text-[11px] text-surface-muted">
            <span>SportAI Suite v14 · NXS National Complex · Proctor, MN</span>
            <a href="mailto:shaun.marline@gmail.com" className="hover:text-gold transition-colors">shaun.marline@gmail.com</a>
          </div>
        </div>
      </main>
    </div>
  )
}
