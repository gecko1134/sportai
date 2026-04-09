"use client"

import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  Building2, MapPin, Users, Brain, CreditCard, Rocket,
  CheckCircle2, ChevronRight, Plus, Trash2, Zap
} from "lucide-react"
import axios from "axios"
import Cookies from "js-cookie"
import { cn } from "@/lib/utils"
import { useRouter } from "next/navigation"

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"
const api = axios.create({ baseURL: BASE })
api.interceptors.request.use(c => { const t = Cookies.get("access_token"); if (t) c.headers.Authorization = `Bearer ${t}`; return c })

// ─── Types ────────────────────────────────────────────────────────────────────

interface Surface { name: string; surface_type: string; dimensions: string; hourly_rate: number; prime_rate: number; is_indoor: boolean }
interface StaffInvite { email: string; first_name: string; last_name: string; role: string }

const STEPS = [
  { id: "organization", label: "Organization",   icon: Building2, color: "text-blue-400"   },
  { id: "facilities",   label: "Surfaces",        icon: MapPin,    color: "text-emerald-400"},
  { id: "staff",        label: "Team",            icon: Users,     color: "text-purple-400" },
  { id: "modules",      label: "AI Modules",      icon: Brain,     color: "text-gold"       },
  { id: "billing",      label: "Plan",            icon: CreditCard, color: "text-pink-400"  },
  { id: "complete",     label: "Go Live",         icon: Rocket,    color: "text-emerald-400"},
]

const SURFACE_TYPES = ["court", "turf", "field", "ice", "pool", "track", "dome", "batting_cage", "other"]
const ROLES = ["staff", "admin", "investor"]

const AI_MODULES = [
  { key: "tournament_scheduler", label: "Tournament Scheduler AI",  desc: "AI bracket generation, scheduling optimization",        required: true  },
  { key: "membership_ai",        label: "Membership AI",            desc: "Churn prediction, upgrade radar, LTV forecasting",      required: true  },
  { key: "court_turf_ai",        label: "Court & Turf AI",          desc: "Surface heatmaps, booking optimization",                required: true  },
  { key: "waitlist_ai",          label: "Waitlist AI Engine",       desc: "Priority queue, auto-fill, no-show management",         required: true  },
  { key: "revenue_ai",           label: "Revenue Maximizer AI",     desc: "Cross-stream revenue intelligence, rescue pricing",     required: true  },
  { key: "weather_ai",           label: "Weather AI",               desc: "Storm-surge demand prediction, indoor routing",         required: false },
  { key: "board_ai",             label: "Board AI",                 desc: "Governance tools, board management (Foundation plan)", required: false },
  { key: "foundation_ai",        label: "Foundation AI (LPF)",      desc: "501(c)(3) grant management, scholarship tracking",      required: false },
  { key: "replay_ai",            label: "Replay Store AI",          desc: "Retail social enterprise, equipment exchange",          required: false },
  { key: "org_ai",               label: "Org & Business Plan AI",   desc: "Multi-entity intelligence, business plan generator",   required: false },
]

const PLANS = [
  { tier: "starter",      name: "Starter",      price: 299,  desc: "Single facility, core AI modules",         highlight: false },
  { tier: "professional", name: "Professional", price: 599,  desc: "All 9 AI modules, up to 5 facilities",     highlight: true  },
  { tier: "enterprise",   name: "Enterprise",   price: 1499, desc: "White-label, unlimited, SLA, priority support", highlight: false },
]

// ─── Step Components ──────────────────────────────────────────────────────────

function OrgStep({ onNext }: { onNext(data: object): void }) {
  const [form, setForm] = useState({ facility_name: "", facility_type: "complex", address: "", city: "", state: "", zip_code: "", phone: "", website: "", primary_sport: "multi-sport", court_count: "", turf_sqft_est: "" })
  const set = (k: string, v: string) => setForm(f => ({ ...f, [k]: v }))
  const valid = form.facility_name && form.address && form.city && form.state && form.phone
  return (
    <div className="space-y-5">
      <div>
        <label className="section-label block mb-1.5">Facility Name *</label>
        <input value={form.facility_name} onChange={e => set("facility_name", e.target.value)} placeholder="e.g. Nexus Sports Complex" className="input" />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="section-label block mb-1.5">Facility Type *</label>
          <select value={form.facility_type} onChange={e => set("facility_type", e.target.value)} className="input">
            {["complex", "court_facility", "dome", "field_complex", "rec_center", "mixed"].map(t => <option key={t} value={t}>{t.replace("_", " ")}</option>)}
          </select>
        </div>
        <div>
          <label className="section-label block mb-1.5">Primary Sport</label>
          <input value={form.primary_sport} onChange={e => set("primary_sport", e.target.value)} placeholder="multi-sport" className="input" />
        </div>
      </div>
      <div>
        <label className="section-label block mb-1.5">Street Address *</label>
        <input value={form.address} onChange={e => set("address", e.target.value)} placeholder="704 Kirkus Street" className="input" />
      </div>
      <div className="grid grid-cols-3 gap-3">
        <div className="col-span-1"><label className="section-label block mb-1.5">City *</label><input value={form.city} onChange={e => set("city", e.target.value)} placeholder="Proctor" className="input" /></div>
        <div><label className="section-label block mb-1.5">State *</label><input value={form.state} onChange={e => set("state", e.target.value)} placeholder="MN" className="input" /></div>
        <div><label className="section-label block mb-1.5">ZIP *</label><input value={form.zip_code} onChange={e => set("zip_code", e.target.value)} placeholder="55810" className="input" /></div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div><label className="section-label block mb-1.5">Phone *</label><input value={form.phone} onChange={e => set("phone", e.target.value)} placeholder="(218) 260-8747" className="input" /></div>
        <div><label className="section-label block mb-1.5">Website</label><input value={form.website} onChange={e => set("website", e.target.value)} placeholder="https://nexusdomes.com" className="input" /></div>
      </div>
      <button disabled={!valid} onClick={() => onNext(form)} className="btn-primary w-full justify-center disabled:opacity-40">
        Continue <ChevronRight size={16} />
      </button>
    </div>
  )
}

function FacilitiesStep({ onNext }: { onNext(data: object): void }) {
  const [surfaces, setSurfaces] = useState<Surface[]>([{ name: "", surface_type: "court", dimensions: "", hourly_rate: 80, prime_rate: 120, is_indoor: true }])
  const [amenities, setAmenities] = useState({ has_locker_rooms: false, has_concessions: false, has_pro_shop: false, has_viewing_areas: false })

  const addSurface = () => setSurfaces(s => [...s, { name: "", surface_type: "court", dimensions: "", hourly_rate: 80, prime_rate: 120, is_indoor: true }])
  const removeSurface = (i: number) => setSurfaces(s => s.filter((_, idx) => idx !== i))
  const updateSurface = (i: number, k: keyof Surface, v: any) => setSurfaces(s => s.map((surf, idx) => idx === i ? { ...surf, [k]: v } : surf))
  const valid = surfaces.every(s => s.name && s.surface_type)

  return (
    <div className="space-y-4">
      <div className="space-y-3">
        {surfaces.map((surf, i) => (
          <div key={i} className="card p-4 space-y-3">
            <div className="flex items-center justify-between">
              <p className="text-sm font-semibold text-white">Surface {i + 1}</p>
              {surfaces.length > 1 && <button onClick={() => removeSurface(i)} className="text-red-400 hover:text-red-300"><Trash2 size={14} /></button>}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div><label className="section-label block mb-1">Name *</label><input value={surf.name} onChange={e => updateSurface(i, "name", e.target.value)} placeholder="Court 1 / Main Turf" className="input text-sm" /></div>
              <div>
                <label className="section-label block mb-1">Type *</label>
                <select value={surf.surface_type} onChange={e => updateSurface(i, "surface_type", e.target.value)} className="input text-sm">
                  {SURFACE_TYPES.map(t => <option key={t}>{t}</option>)}
                </select>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div><label className="section-label block mb-1">Dimensions</label><input value={surf.dimensions} onChange={e => updateSurface(i, "dimensions", e.target.value)} placeholder="84'×50'" className="input text-sm" /></div>
              <div><label className="section-label block mb-1">Off-Peak Rate/hr</label><input type="number" value={surf.hourly_rate} onChange={e => updateSurface(i, "hourly_rate", +e.target.value)} className="input text-sm" /></div>
              <div><label className="section-label block mb-1">Prime Rate/hr</label><input type="number" value={surf.prime_rate} onChange={e => updateSurface(i, "prime_rate", +e.target.value)} className="input text-sm" /></div>
            </div>
            <label className="flex items-center gap-2 text-sm text-surface-muted cursor-pointer">
              <input type="checkbox" checked={surf.is_indoor} onChange={e => updateSurface(i, "is_indoor", e.target.checked)} className="rounded" />
              Indoor surface
            </label>
          </div>
        ))}
      </div>
      <button onClick={addSurface} className="btn-secondary w-full justify-center text-sm"><Plus size={14} /> Add Surface</button>
      <div className="card p-4">
        <p className="section-label mb-3">Amenities</p>
        <div className="grid grid-cols-2 gap-2">
          {[["has_locker_rooms","Locker Rooms"],["has_concessions","Concessions"],["has_pro_shop","Pro Shop"],["has_viewing_areas","Viewing Areas"]].map(([k, label]) => (
            <label key={k} className="flex items-center gap-2 text-sm text-surface-muted cursor-pointer">
              <input type="checkbox" checked={(amenities as any)[k]} onChange={e => setAmenities(a => ({ ...a, [k]: e.target.checked }))} className="rounded" />
              {label}
            </label>
          ))}
        </div>
      </div>
      <button disabled={!valid} onClick={() => onNext({ surfaces, ...amenities })} className="btn-primary w-full justify-center disabled:opacity-40">
        Continue <ChevronRight size={16} />
      </button>
    </div>
  )
}

function StaffStep({ onNext, onSkip }: { onNext(d: object): void; onSkip(): void }) {
  const [invites, setInvites] = useState<StaffInvite[]>([{ email: "", first_name: "", last_name: "", role: "staff" }])
  const add = () => setInvites(s => [...s, { email: "", first_name: "", last_name: "", role: "staff" }])
  const remove = (i: number) => setInvites(s => s.filter((_, idx) => idx !== i))
  const update = (i: number, k: keyof StaffInvite, v: string) => setInvites(s => s.map((inv, idx) => idx === i ? { ...inv, [k]: v } : inv))
  const valid = invites.every(inv => inv.email && inv.first_name && inv.last_name)

  return (
    <div className="space-y-4">
      <div className="space-y-3">
        {invites.map((inv, i) => (
          <div key={i} className="card p-4 space-y-3">
            <div className="flex items-center justify-between">
              <p className="text-sm font-semibold text-white">Team Member {i + 1}</p>
              {invites.length > 1 && <button onClick={() => remove(i)} className="text-red-400 hover:text-red-300"><Trash2 size={14} /></button>}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div><label className="section-label block mb-1">First Name *</label><input value={inv.first_name} onChange={e => update(i, "first_name", e.target.value)} placeholder="Shaun" className="input text-sm" /></div>
              <div><label className="section-label block mb-1">Last Name *</label><input value={inv.last_name} onChange={e => update(i, "last_name", e.target.value)} placeholder="Marline" className="input text-sm" /></div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div><label className="section-label block mb-1">Email *</label><input type="email" value={inv.email} onChange={e => update(i, "email", e.target.value)} placeholder="shaun@facility.com" className="input text-sm" /></div>
              <div>
                <label className="section-label block mb-1">Role</label>
                <select value={inv.role} onChange={e => update(i, "role", e.target.value)} className="input text-sm">
                  {ROLES.map(r => <option key={r}>{r}</option>)}
                </select>
              </div>
            </div>
          </div>
        ))}
      </div>
      <button onClick={add} className="btn-secondary w-full justify-center text-sm"><Plus size={14} /> Add Team Member</button>
      <div className="flex gap-3">
        <button onClick={onSkip} className="btn-secondary flex-1 justify-center text-sm">Skip for now</button>
        <button disabled={!valid} onClick={() => onNext({ invites })} className="btn-primary flex-[2] justify-center disabled:opacity-40">
          Send Invites <ChevronRight size={16} />
        </button>
      </div>
    </div>
  )
}

function ModulesStep({ onNext }: { onNext(d: object): void }) {
  const [selected, setSelected] = useState<Record<string, boolean>>(
    Object.fromEntries(AI_MODULES.map(m => [m.key, m.required]))
  )
  const toggle = (key: string) => { if (AI_MODULES.find(m => m.key === key)?.required) return; setSelected(s => ({ ...s, [key]: !s[key] })) }
  const count = Object.values(selected).filter(Boolean).length

  return (
    <div className="space-y-4">
      <p className="text-surface-muted text-sm">Select which AI modules to enable. Core modules are always included.</p>
      <div className="space-y-2">
        {AI_MODULES.map(m => {
          const on = selected[m.key]
          return (
            <button key={m.key} onClick={() => toggle(m.key)}
              className={cn("w-full flex items-center gap-3 p-3.5 rounded-xl border text-left transition-all",
                on ? "border-gold/40 bg-gold/5" : "border-surface-border bg-surface hover:border-surface-border/80",
                m.required && "cursor-default"
              )}>
              <div className={cn("w-5 h-5 rounded border-2 flex items-center justify-center shrink-0 transition-colors",
                on ? "bg-gold border-gold" : "border-surface-border")}>
                {on && <CheckCircle2 size={12} className="text-navy" />}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold text-white">{m.label}</span>
                  {m.required && <span className="badge-gold text-[9px] px-1.5">CORE</span>}
                </div>
                <p className="text-[11px] text-surface-muted">{m.desc}</p>
              </div>
            </button>
          )
        })}
      </div>
      <button onClick={() => onNext(selected)} className="btn-primary w-full justify-center">
        Enable {count} Module{count !== 1 ? "s" : ""} <ChevronRight size={16} />
      </button>
    </div>
  )
}

function BillingStep({ onNext }: { onNext(tier: string): void }) {
  const [selected, setSelected] = useState("professional")
  const [annual, setAnnual] = useState(false)

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-center gap-3 mb-2">
        <span className={cn("text-sm", !annual ? "text-white font-semibold" : "text-surface-muted")}>Monthly</span>
        <button onClick={() => setAnnual(!annual)} className={cn("w-12 h-6 rounded-full transition-colors relative", annual ? "bg-gold" : "bg-surface-border")}>
          <span className={cn("absolute top-1 w-4 h-4 rounded-full bg-white shadow transition-all", annual ? "left-7" : "left-1")} />
        </button>
        <span className={cn("text-sm", annual ? "text-white font-semibold" : "text-surface-muted")}>Annual <span className="text-emerald-400 text-xs font-bold">SAVE 17%</span></span>
      </div>
      <div className="space-y-3">
        {PLANS.map(plan => {
          const price = annual ? Math.round(plan.price * 0.83) : plan.price
          const active = selected === plan.tier
          return (
            <button key={plan.tier} onClick={() => setSelected(plan.tier)}
              className={cn("w-full p-4 rounded-xl border text-left transition-all", active ? "border-gold bg-gold/5 ring-1 ring-gold/30" : "border-surface-border bg-surface hover:border-gold/30")}>
              <div className="flex items-start justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-white">{plan.name}</span>
                    {plan.highlight && <span className="badge-gold text-[9px] px-1.5">MOST POPULAR</span>}
                  </div>
                  <p className="text-[11px] text-surface-muted mt-0.5">{plan.desc}</p>
                </div>
                <div className="text-right shrink-0">
                  <p className="font-display text-2xl text-gold">${price}</p>
                  <p className="text-[10px] text-surface-muted">/month</p>
                </div>
              </div>
            </button>
          )
        })}
      </div>
      <p className="text-[11px] text-surface-muted text-center">14-day free trial · No credit card required to start</p>
      <button onClick={() => onNext(selected)} className="btn-primary w-full justify-center">
        Start Free Trial <ChevronRight size={16} />
      </button>
    </div>
  )
}

function CompleteStep({ facilityName, onFinish }: { facilityName: string; onFinish(): void }) {
  return (
    <div className="text-center space-y-6 py-4">
      <div className="w-20 h-20 rounded-full bg-emerald-400/10 border-2 border-emerald-400 flex items-center justify-center mx-auto">
        <Rocket size={36} className="text-emerald-400" />
      </div>
      <div>
        <h3 className="font-display text-3xl text-white tracking-wide mb-2">You're Live!</h3>
        <p className="text-surface-muted text-sm">{facilityName || "Your facility"} is now powered by SportAI.</p>
      </div>
      <div className="card p-4 text-left space-y-2">
        {["Facility profile created", "Surfaces configured for AI optimization", "Team invites sent", "AI modules activated", "Revenue targets initialized"].map(item => (
          <div key={item} className="flex items-center gap-2.5 text-sm">
            <CheckCircle2 size={14} className="text-emerald-400 shrink-0" />
            <span className="text-white">{item}</span>
          </div>
        ))}
      </div>
      <button onClick={onFinish} className="btn-primary w-full justify-center text-base">
        <Zap size={16} /> Go to Dashboard
      </button>
    </div>
  )
}

// ─── Main Wizard ──────────────────────────────────────────────────────────────

export default function OnboardingWizard() {
  const router = useRouter()
  const qc = useQueryClient()
  const [currentStep, setCurrentStep] = useState(0)
  const [facilityName, setFacilityName] = useState("")
  const [toast, setToast] = useState<string | null>(null)

  const show = (msg: string) => { setToast(msg); setTimeout(() => setToast(null), 3000) }
  const next = () => setCurrentStep(s => Math.min(s + 1, STEPS.length - 1))

  const orgMutation     = useMutation({ mutationFn: (d: object) => api.post("/api/onboarding/organization", d).then(r => r.data),    onSuccess: (_, vars: any) => { setFacilityName(vars.facility_name); next() } })
  const facilMutation   = useMutation({ mutationFn: (d: object) => api.post("/api/onboarding/facilities", d).then(r => r.data),      onSuccess: () => next() })
  const staffMutation   = useMutation({ mutationFn: (d: object) => api.post("/api/onboarding/staff", d).then(r => r.data),           onSuccess: (d: any) => { show(`✅ ${d.count} invite${d.count !== 1 ? "s" : ""} sent`); next() } })
  const modulesMutation = useMutation({ mutationFn: (d: object) => api.post("/api/onboarding/modules", d).then(r => r.data),         onSuccess: () => next() })
  const completeMutation = useMutation({ mutationFn: (tier: string) => api.post("/api/onboarding/complete", { plan_tier: tier, accept_tos: true, accept_privacy: true }).then(r => r.data), onSuccess: () => next() })

  const isLoading = orgMutation.isPending || facilMutation.isPending || staffMutation.isPending || modulesMutation.isPending || completeMutation.isPending

  return (
    <div className="min-h-screen bg-navy-dark flex items-center justify-center p-6">
      {toast && <div className="fixed top-4 right-4 z-50 px-4 py-3 rounded-xl text-sm font-semibold border bg-navy border-gold text-white shadow-2xl">{toast}</div>}

      <div className="w-full max-w-xl">
        {/* Logo */}
        <div className="flex items-center justify-center gap-3 mb-8">
          <div className="w-10 h-10 rounded-lg bg-gold flex items-center justify-center">
            <span className="font-display text-navy text-lg">NXS</span>
          </div>
          <div>
            <p className="font-display text-2xl text-white tracking-wide">SportAI Suite</p>
            <p className="text-surface-muted text-xs">Facility Setup Wizard</p>
          </div>
        </div>

        {/* Step Progress */}
        <div className="flex items-center justify-between mb-8 px-2">
          {STEPS.map((step, i) => {
            const Icon = step.icon
            const done = i < currentStep
            const active = i === currentStep
            return (
              <div key={step.id} className="flex items-center">
                <div className="flex flex-col items-center gap-1">
                  <div className={cn("w-9 h-9 rounded-full flex items-center justify-center border-2 transition-all",
                    done   ? "bg-gold border-gold"           :
                    active ? "bg-surface border-gold shadow-lg shadow-gold/20" :
                             "bg-surface border-surface-border")}>
                    {done ? <CheckCircle2 size={16} className="text-navy" /> : <Icon size={16} className={active ? step.color : "text-surface-muted"} />}
                  </div>
                  <span className={cn("text-[10px] font-semibold tracking-wider hidden sm:block",
                    active ? "text-white" : done ? "text-gold" : "text-surface-muted")}>
                    {step.label}
                  </span>
                </div>
                {i < STEPS.length - 1 && (
                  <div className={cn("h-px flex-1 mx-2 transition-colors", i < currentStep ? "bg-gold" : "bg-surface-border")} style={{ minWidth: 20 }} />
                )}
              </div>
            )
          })}
        </div>

        {/* Card */}
        <div className="card p-6">
          <div className="mb-6">
            <h2 className="font-display text-2xl text-white tracking-wide">{
              ["Tell us about your facility", "Configure your surfaces", "Invite your team", "Select AI modules", "Choose your plan", "You're all set!"][currentStep]
            }</h2>
            <p className="text-surface-muted text-sm mt-1">{
              ["Basic information to personalize SportAI for your facility.", "Add every court, turf, field, or surface you operate.", "Invite staff who will manage the platform.", "Choose which AI modules to activate.", "Select a plan. 14-day free trial on all plans.", ""][currentStep]
            }</p>
          </div>

          {isLoading ? (
            <div className="py-12 text-center"><div className="w-8 h-8 border-2 border-gold border-t-transparent rounded-full animate-spin mx-auto mb-3" /><p className="text-surface-muted text-sm">Saving…</p></div>
          ) : (
            <>
              {currentStep === 0 && <OrgStep     onNext={d => orgMutation.mutate(d)} />}
              {currentStep === 1 && <FacilitiesStep onNext={d => facilMutation.mutate(d)} />}
              {currentStep === 2 && <StaffStep    onNext={d => staffMutation.mutate(d)} onSkip={next} />}
              {currentStep === 3 && <ModulesStep  onNext={d => modulesMutation.mutate(d)} />}
              {currentStep === 4 && <BillingStep  onNext={tier => completeMutation.mutate(tier)} />}
              {currentStep === 5 && <CompleteStep facilityName={facilityName} onFinish={() => router.push("/dashboard")} />}
            </>
          )}
        </div>

        {currentStep < STEPS.length - 1 && (
          <p className="text-center text-surface-muted text-xs mt-4">Step {currentStep + 1} of {STEPS.length}</p>
        )}
      </div>
    </div>
  )
}
