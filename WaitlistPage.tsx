"use client"

import { useState } from "react"
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { ListOrdered, Zap, AlertTriangle, CheckCircle2, ChevronDown, ChevronRight, Trophy, Users, Calendar, Crown } from "lucide-react"
import axios from "axios"
import Cookies from "js-cookie"
import { cn } from "@/lib/utils"

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"

const api = axios.create({ baseURL: BASE, headers: { "Content-Type": "application/json" } })
api.interceptors.request.use((c) => {
  const t = Cookies.get("access_token")
  if (t) c.headers.Authorization = `Bearer ${t}`
  return c
})

// ─── Types ────────────────────────────────────────────────────────────────────

type WaitlistType  = "court" | "league" | "tournament" | "membership"
type MemberTier    = "Charter" | "VIP" | "Active" | "Standard"

interface ScoreBreakdown { tier_weight: number; wait_time_bonus: number; fairness_penalty: number; ai_random_factor: number }
interface QueueEntry {
  id: string; queue_ref: string; member_id: string; member_name: string
  member_tier: MemberTier; waitlist_type: WaitlistType; slot_label: string
  priority_score: number; status: string; position: number
  joined_at: string; offered_at: string | null; offer_expires_at: string | null
  recent_wins: number; score_breakdown: ScoreBreakdown
}
interface QueueSummary {
  waitlist_type: string; total_waiting: number; total_offered: number
  total_accepted: number; fill_rate_pct: number; avg_wait_minutes: number; queue: QueueEntry[]
}
interface FillRates { [k: string]: { accepted: number; total_resolved: number; fill_rate_pct: number } }

// ─── Config ───────────────────────────────────────────────────────────────────

const TYPES = [
  { key: "court"      as WaitlistType, label: "Court / Turf",        icon: Calendar, color: "text-blue-400",   badge: "bg-blue-400/10 text-blue-400"   },
  { key: "league"     as WaitlistType, label: "League / Program",     icon: Users,    color: "text-emerald-400", badge: "bg-emerald-400/10 text-emerald-400" },
  { key: "tournament" as WaitlistType, label: "Tournament",           icon: Trophy,   color: "text-purple-400",  badge: "bg-purple-400/10 text-purple-400"  },
  { key: "membership" as WaitlistType, label: "Membership Priority",  icon: Crown,    color: "text-gold",        badge: "bg-gold/10 text-gold"              },
]

const TIER_COLOR: Record<MemberTier, string> = {
  Charter: "text-yellow-400", VIP: "text-gold", Active: "text-blue-400", Standard: "text-surface-muted",
}
const TIER_WEIGHT: Record<MemberTier, number> = { Charter: 40, VIP: 30, Active: 20, Standard: 10 }

// ─── API calls ────────────────────────────────────────────────────────────────

const fetchQueue      = (t: WaitlistType) => api.get<QueueSummary>(`/api/waitlist/queue/${t}`).then(r => r.data)
const fetchFillRates  = ()                => api.get<FillRates>("/api/waitlist/analytics/fill-rate").then(r => r.data)
const triggerFill     = (b: object)       => api.post("/api/waitlist/trigger-auto-fill", b).then(r => r.data)
const joinQueue       = (b: object)       => api.post("/api/waitlist/join", b).then(r => r.data)
const noShow          = (b: object)       => api.post("/api/waitlist/no-show", b).then(r => r.data)

// ─── Sub-components ───────────────────────────────────────────────────────────

function ScoreMeter({ score }: { score: number }) {
  const color = score >= 80 ? "bg-emerald-400" : score >= 55 ? "bg-gold" : "bg-red-400"
  const text  = score >= 80 ? "text-emerald-400" : score >= 55 ? "text-gold" : "text-red-400"
  return (
    <div className="flex items-center gap-2 mt-1">
      <div className="flex-1 h-[3px] rounded-full bg-surface-border overflow-hidden">
        <div className={cn("h-full rounded-full transition-all", color)} style={{ width: `${Math.min(100, score)}%` }} />
      </div>
      <span className={cn("font-mono text-[11px] font-bold min-w-[28px] text-right", text)}>{score}</span>
    </div>
  )
}

function StatCard({ label, value, sub, className }: { label: string; value: string | number; sub?: string; className?: string }) {
  return (
    <div className="card flex-1 min-w-[120px] p-4">
      <p className="section-label mb-1">{label}</p>
      <p className={cn("font-display text-3xl leading-none", className ?? "text-gold")}>{value}</p>
      {sub && <p className="text-surface-muted text-[11px] mt-1">{sub}</p>}
    </div>
  )
}

function QueueCard({ entry, onOffer, onNoShow }: { entry: QueueEntry; onOffer(e: QueueEntry): void; onNoShow(e: QueueEntry): void }) {
  const [open, setOpen] = useState(false)
  const tc = TIER_COLOR[entry.member_tier]
  const scoreColor = entry.priority_score >= 80 ? "text-emerald-400" : entry.priority_score >= 55 ? "text-gold" : "text-red-400"
  return (
    <div className={cn("card overflow-hidden transition-all", open && "ring-1 ring-gold/30")}>
      <button onClick={() => setOpen(!open)} className="w-full flex items-center gap-3 p-3 text-left hover:bg-white/[0.02] transition-colors">
        <span className="w-7 h-7 rounded-full bg-navy flex items-center justify-center text-[11px] font-black text-gold font-mono shrink-0">
          {entry.position}
        </span>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold text-white">{entry.member_name}</span>
            <span className={cn("text-[11px] font-semibold", tc)}>{entry.member_tier}</span>
          </div>
          <p className="text-surface-muted text-[11px] truncate">{entry.slot_label}</p>
          <ScoreMeter score={entry.priority_score} />
        </div>
        <div className="flex flex-col items-end gap-1 shrink-0">
          <span className="badge-gold text-[9px] px-1.5">{entry.status}</span>
          {open ? <ChevronDown size={12} className="text-surface-muted" /> : <ChevronRight size={12} className="text-surface-muted" />}
        </div>
      </button>

      {open && (
        <div className="border-t border-surface-border px-3 pb-3 pt-2">
          <p className="section-label mb-2">Score Breakdown</p>
          <div className="space-y-1 mb-3">
            {[
              { label: "Tier Weight",       val: `+${entry.score_breakdown.tier_weight}`,      cls: tc           },
              { label: "Wait Time Bonus",   val: `+${entry.score_breakdown.wait_time_bonus}`,  cls: "text-blue-400"   },
              { label: "Fairness Penalty",  val: `-${entry.score_breakdown.fairness_penalty}`, cls: "text-red-400"    },
              { label: "AI Random Factor",  val: `+${entry.score_breakdown.ai_random_factor}`, cls: "text-purple-400" },
            ].map(r => (
              <div key={r.label} className="flex justify-between text-[11px] border-b border-surface-border pb-0.5">
                <span className="text-surface-muted">{r.label}</span>
                <span className={cn("font-mono font-bold", r.cls)}>{r.val}</span>
              </div>
            ))}
            <div className="flex justify-between text-[11px] pt-0.5">
              <span className="font-semibold text-white">Total</span>
              <span className={cn("font-mono font-bold", scoreColor)}>{entry.priority_score}</span>
            </div>
          </div>
          <div className="flex gap-2">
            <button onClick={() => onOffer(entry)} className="flex-1 py-1.5 text-[11px] font-bold rounded border border-gold/40 text-gold hover:bg-gold/10 transition-colors">
              ⚡ Trigger Offer
            </button>
            <button onClick={() => onNoShow(entry)} className="flex-1 py-1.5 text-[11px] font-bold rounded border border-red-400/40 text-red-400 hover:bg-red-400/10 transition-colors">
              ❌ No-Show
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

function Toast({ msg, color }: { msg: string; color: string }) {
  return (
    <div className="fixed top-4 right-4 z-50 px-4 py-3 rounded-xl text-sm font-semibold shadow-2xl border bg-navy"
      style={{ borderColor: color }}>
      {msg}
    </div>
  )
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function WaitlistPage() {
  const qc = useQueryClient()
  const [activeType, setActiveType]   = useState<WaitlistType>("court")
  const [toast, setToast]             = useState<{ msg: string; color: string } | null>(null)
  const [addOpen, setAddOpen]         = useState(false)
  const [form, setForm]               = useState({ name: "", tier: "Active" as MemberTier, slot: "" })

  const show = (msg: string, color = "#C9A84C") => {
    setToast({ msg, color })
    setTimeout(() => setToast(null), 3500)
  }

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["waitlist-queue", activeType] })
    qc.invalidateQueries({ queryKey: ["waitlist-fill-rates"] })
  }

  const { data: queue, isLoading }         = useQuery({ queryKey: ["waitlist-queue", activeType], queryFn: () => fetchQueue(activeType), refetchInterval: 30_000 })
  const { data: fillRates }                = useQuery({ queryKey: ["waitlist-fill-rates"], queryFn: fetchFillRates, refetchInterval: 60_000 })

  const fillMutation  = useMutation({ mutationFn: triggerFill,  onSuccess: (d: any) => { show(d.status === "offered" ? `⚡ Offer sent to ${d.offered_to}` : "No queue members", d.status === "offered" ? "#C9A84C" : "#EF4444"); invalidate() } })
  const joinMutation  = useMutation({ mutationFn: joinQueue,    onSuccess: (d: any) => { show(`✅ ${d.member_name} added — Score: ${d.priority_score}`, "#4A9EFF"); setAddOpen(false); setForm({ name: "", tier: "Active", slot: "" }); invalidate() } })
  const noShowMutation = useMutation({ mutationFn: noShow,      onSuccess: () => { show("🚨 No-show recorded — slot released", "#EF4444"); invalidate() } })

  const activeCfg = TYPES.find(t => t.key === activeType)!

  return (
    <div className="p-6 space-y-6 max-w-screen-xl">
      {toast && <Toast {...toast} />}

      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <div className="flex items-center gap-3">
            <ListOrdered className="text-gold" size={22} />
            <h1 className="font-display text-3xl text-white tracking-wide">Waitlist AI Engine</h1>
            <span className="badge-gold text-[10px] px-2">AI</span>
          </div>
          <p className="text-surface-muted text-sm mt-1">Priority queue · Auto-fill · No-show management</p>
        </div>
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          <span className="text-emerald-400 text-xs font-bold">LIVE</span>
        </div>
      </div>

      {/* Fill Rate Strip */}
      {fillRates && (
        <div className="grid grid-cols-4 gap-3">
          {TYPES.map(t => {
            const d = fillRates[t.key]
            const Icon = t.icon
            return (
              <div key={t.key} className="card p-4">
                <div className="flex items-center gap-2 mb-2">
                  <Icon size={14} className={t.color} />
                  <span className="section-label">{t.label.split(" / ")[0].toUpperCase()}</span>
                </div>
                <p className={cn("font-display text-3xl", t.color)}>{d?.fill_rate_pct ?? 0}%</p>
                <p className="text-surface-muted text-[11px] mt-0.5">fill rate · {d?.accepted ?? 0} accepted</p>
              </div>
            )
          })}
        </div>
      )}

      <div className="grid grid-cols-[360px_1fr] gap-6">

        {/* Queue Panel */}
        <div className="card overflow-hidden flex flex-col" style={{ minHeight: 600 }}>

          {/* Type Tabs */}
          <div className="grid grid-cols-2 border-b border-surface-border">
            {TYPES.map(t => {
              const Icon = t.icon
              const active = activeType === t.key
              return (
                <button key={t.key} onClick={() => setActiveType(t.key)}
                  className={cn("py-2.5 px-2 text-[11px] font-bold flex items-center justify-center gap-1.5 border-b-2 transition-colors",
                    active ? "border-gold bg-white/5 text-white" : "border-transparent text-surface-muted hover:text-white")}>
                  <Icon size={12} />
                  <span>{t.key === "court" ? "Court" : t.key === "league" ? "League" : t.key === "tournament" ? "Tournament" : "Membership"}</span>
                  {queue && activeType === t.key && (
                    <span className="badge-gold text-[9px] px-1.5">{queue.total_waiting}</span>
                  )}
                </button>
              )
            })}
          </div>

          {/* Header */}
          <div className="flex items-center justify-between px-4 py-3 border-b border-surface-border">
            <div>
              <p className={cn("text-sm font-semibold", activeCfg.color)}>{activeCfg.label}</p>
              <p className="text-surface-muted text-[11px]">{queue?.total_waiting ?? 0} waiting · by priority score</p>
            </div>
            <button onClick={() => setAddOpen(!addOpen)}
              className="text-[11px] font-bold px-3 py-1.5 rounded border border-gold/40 text-gold hover:bg-gold/10 transition-colors">
              + Add
            </button>
          </div>

          {/* Add Form */}
          {addOpen && (
            <div className="px-4 py-3 bg-black/20 border-b border-surface-border space-y-2">
              <input value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
                placeholder="Member name"
                className="w-full bg-surface border border-surface-border rounded-lg px-3 py-2 text-sm text-white placeholder-surface-muted outline-none focus:border-gold/50" />
              <input value={form.slot} onChange={e => setForm(f => ({ ...f, slot: e.target.value }))}
                placeholder="Slot (e.g. Tue 6–7pm · Court 1)"
                className="w-full bg-surface border border-surface-border rounded-lg px-3 py-2 text-sm text-white placeholder-surface-muted outline-none focus:border-gold/50" />
              <select value={form.tier} onChange={e => setForm(f => ({ ...f, tier: e.target.value as MemberTier }))}
                className="w-full bg-surface border border-surface-border rounded-lg px-3 py-2 text-sm text-white outline-none focus:border-gold/50">
                {(["Charter", "VIP", "Active", "Standard"] as MemberTier[]).map(t => <option key={t}>{t}</option>)}
              </select>
              <div className="flex gap-2">
                <button onClick={() => setAddOpen(false)} className="flex-1 py-1.5 text-[11px] font-bold rounded border border-surface-border text-surface-muted">Cancel</button>
                <button disabled={joinMutation.isPending} onClick={() => joinMutation.mutate({
                  member_id: `MBR-${Math.floor(Math.random() * 900) + 100}`,
                  member_name: form.name, member_tier: form.tier,
                  waitlist_type: activeType, slot_label: form.slot,
                })} className="flex-[2] py-1.5 text-[11px] font-black rounded bg-gold text-navy disabled:opacity-50">
                  {joinMutation.isPending ? "Adding…" : "Add to Queue"}
                </button>
              </div>
            </div>
          )}

          {/* List */}
          <div className="flex-1 overflow-y-auto p-3 space-y-2">
            {isLoading
              ? <p className="text-center text-surface-muted text-sm py-12">Loading…</p>
              : !queue?.queue.length
              ? <p className="text-center text-surface-muted text-sm py-12">No members in queue</p>
              : queue.queue.map(entry => (
                <QueueCard key={entry.id} entry={entry}
                  onOffer={e => fillMutation.mutate({ waitlist_type: activeType, slot_label: e.slot_label, triggered_by: "staff" })}
                  onNoShow={e => noShowMutation.mutate({ booking_ref: e.queue_ref, member_id: e.member_id, slot_label: e.slot_label, scheduled_at: new Date().toISOString(), waitlist_type: activeType })} />
              ))
            }
          </div>
        </div>

        {/* Right Panel */}
        <div className="space-y-4">

          {/* Stats */}
          <div className="flex gap-3 flex-wrap">
            <StatCard label="Waiting"   value={queue?.total_waiting ?? 0} />
            <StatCard label="Offered"   value={queue?.total_offered ?? 0}   className="text-gold" />
            <StatCard label="Accepted"  value={queue?.total_accepted ?? 0}  className="text-emerald-400" />
            <StatCard label="Fill Rate" value={`${queue?.fill_rate_pct ?? 0}%`} className="text-blue-400" />
            <StatCard label="Avg Wait"  value={`${Math.round(queue?.avg_wait_minutes ?? 0)}m`} className="text-purple-400" />
          </div>

          {/* Priority Model */}
          <div className="card p-5">
            <p className="section-label mb-3">AI Priority Model</p>
            <div className="grid grid-cols-2 gap-2 mb-3">
              {(["Charter", "VIP", "Active", "Standard"] as MemberTier[]).map(tier => (
                <div key={tier} className="bg-surface rounded-lg p-3 flex items-center gap-3 border border-surface-border">
                  <div className="flex-1">
                    <p className={cn("text-sm font-semibold", TIER_COLOR[tier])}>{tier}</p>
                    <div className="h-1 rounded-full bg-surface-border mt-1.5 overflow-hidden">
                      <div className={cn("h-full rounded-full", {
                        "bg-yellow-400": tier === "Charter", "bg-gold": tier === "VIP",
                        "bg-blue-400": tier === "Active", "bg-surface-muted": tier === "Standard",
                      })} style={{ width: `${TIER_WEIGHT[tier]}%` }} />
                    </div>
                  </div>
                  <span className={cn("font-mono text-base font-black", TIER_COLOR[tier])}>+{TIER_WEIGHT[tier]}</span>
                </div>
              ))}
            </div>
            <div className="bg-surface rounded-lg p-3 flex flex-wrap gap-4 text-[11px] text-surface-muted">
              <span>🕐 Wait bonus: <strong className="text-blue-400">+3/hr</strong></span>
              <span>⚖️ Fairness: <strong className="text-red-400">-8/win</strong></span>
              <span>🎲 AI noise: <strong className="text-purple-400">+2–8</strong></span>
              <span>⏱ Offer window: <strong className="text-gold">15 min</strong></span>
            </div>
          </div>

          {/* Auto-Fill Trigger */}
          <div className="card p-5 flex items-center gap-5">
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-1">
                <Zap size={14} className="text-gold" />
                <p className="font-semibold text-sm text-white">Auto-Fill Simulator</p>
              </div>
              <p className="text-surface-muted text-[11px]">
                Trigger a cancellation for the active queue — sends a timed offer to the #1 ranked member
              </p>
            </div>
            <button
              disabled={fillMutation.isPending}
              onClick={() => fillMutation.mutate({ waitlist_type: activeType, slot_label: queue?.queue[0]?.slot_label ?? "Open Slot", triggered_by: "staff" })}
              className="btn-primary shrink-0 disabled:opacity-50">
              {fillMutation.isPending ? "Sending…" : "Simulate Cancel"}
            </button>
          </div>

          {/* API Reference */}
          <div className="card p-5">
            <p className="section-label mb-3">API Endpoints</p>
            <div className="space-y-1.5 font-mono text-[11px]">
              {[
                ["POST", "/api/waitlist/join",                "text-emerald-400"],
                ["POST", "/api/waitlist/trigger-auto-fill",   "text-emerald-400"],
                ["POST", "/api/waitlist/respond-offer",       "text-emerald-400"],
                ["POST", "/api/waitlist/no-show",             "text-emerald-400"],
                ["GET",  "/api/waitlist/queue/{type}",        "text-blue-400"   ],
                ["GET",  "/api/waitlist/member/{id}",         "text-blue-400"   ],
                ["GET",  "/api/waitlist/analytics/fill-rate", "text-blue-400"   ],
                ["DEL",  "/api/waitlist/leave/{ref}",         "text-red-400"    ],
              ].map(([method, path, cls]) => (
                <div key={path} className="flex items-center gap-3">
                  <span className={cn("w-9 text-right font-bold shrink-0", cls)}>{method}</span>
                  <span className="text-surface-muted">{path}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
