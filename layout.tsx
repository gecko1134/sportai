'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  Users, Brain, Zap, TrendingUp, TrendingDown, AlertTriangle,
  CheckCircle, Clock, Star, ArrowUpRight, RefreshCw,
  BarChart2, Send, Target, ChevronRight, Sparkles, Shield,
  Heart, UserX, UserCheck, DollarSign, Activity,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import api from '@/lib/api'

// ── Types ─────────────────────────────────────────────────────────────────────

interface PortfolioSummary {
  generated_at: string; total_active: number; mrr: number; arr: number
  avg_health_score: number; critical_count: number; at_risk_count: number
  champion_count: number; lapsed_count: number; winback_pipeline: number
  top_tier: string; ai_narrative: string
}
interface RiskItem {
  member_id: string; name: string; email: string; tier: string
  churn_score: number; risk_level: string; days_since_visit: number
  health_score: number; est_monthly_value: number
  key_signal: string; recommended_action: string
}
interface UpgradeCandidate {
  member_id: string; name: string; current_tier: string; target_tier: string
  current_rate: number; target_rate: number; upgrade_delta: number
  visits_per_month: number; tenure_months: number; confidence: string; reason: string
}
interface WinBackMember {
  member_id: string; name: string; email: string; tier: string
  days_inactive: number; last_visit: string | null; total_visits: number
  lifetime_value: number; est_monthly_value: number
  win_back_strategy: string; offer_hook: string
}
interface LTVForecast {
  member_id: string; name: string; tier: string; current_ltv: number
  predicted_ltv_12m: number; predicted_ltv_24m: number
  monthly_rate: number; churn_probability: number
  expected_tenure_months: number; confidence: string
}
interface CohortRow {
  cohort: string; tier: string; enrolled: number; active_90d: number
  retention_pct: number; avg_ltv: number; avg_churn_score: number | null
}
interface RetentionOffer {
  member_id: string; name: string; tier: string; risk_level: string
  offer_type: string; headline: string; body: string; cta: string; urgency: string
  est_value: number; generated_at: string
}
interface BatchResult {
  scored: number; updated: number; critical: number; high_risk: number; duration_ms: number
}
interface CampaignCopy {
  segment: string; subject: string; preview: string; body_html: string
  sms_text: string; push_title: string; push_body: string; generated_at: string
}

// ── API ───────────────────────────────────────────────────────────────────────

const mbrAI = {
  summary:       () => api.get<PortfolioSummary>('/api/membership-ai/summary').then(r => r.data),
  batchScore:    () => api.post<BatchResult>('/api/membership-ai/batch-score').then(r => r.data),
  riskQueue:     () => api.get<RiskItem[]>('/api/membership-ai/risk-queue').then(r => r.data),
  upgradeRadar:  () => api.get<UpgradeCandidate[]>('/api/membership-ai/upgrade-radar').then(r => r.data),
  winBack:       () => api.get<WinBackMember[]>('/api/membership-ai/win-back').then(r => r.data),
  ltvForecast:   () => api.get<LTVForecast[]>('/api/membership-ai/ltv-forecast').then(r => r.data),
  cohort:        () => api.get<CohortRow[]>('/api/membership-ai/cohort').then(r => r.data),
  offer:         (id: string) => api.post<RetentionOffer>(`/api/membership-ai/retention-offer/${id}`).then(r => r.data),
  campaign:      (d: any) => api.post<CampaignCopy>('/api/membership-ai/campaign', d).then(r => r.data),
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function fmt(n: number) {
  if (n >= 1_000_000) return `$${(n/1_000_000).toFixed(1)}M`
  if (n >= 1_000)     return `$${(n/1_000).toFixed(0)}K`
  return `$${n.toFixed(0)}`
}

const TIER_LABELS: Record<string, string> = {
  youth_senior: 'Youth/Senior', community: 'Community',
  premier: 'Premier', championship: 'Championship', elite_performance: 'Elite',
}
const TIER_COLOR: Record<string, string> = {
  youth_senior: 'text-slate-400', community: 'text-blue-400',
  premier: 'text-purple-400', championship: 'text-gold', elite_performance: 'text-green-400',
}
const RISK_CFG = {
  critical: { color: 'text-red-400',    bar: 'bg-red-400',    bg: 'bg-red-400/10 border-red-400/20' },
  high:     { color: 'text-orange-400', bar: 'bg-orange-400', bg: 'bg-orange-400/10 border-orange-400/20' },
  medium:   { color: 'text-yellow-400', bar: 'bg-yellow-400', bg: 'bg-yellow-400/10 border-yellow-400/20' },
  low:      { color: 'text-green-400',  bar: 'bg-green-400',  bg: 'bg-green-400/10 border-green-400/20' },
}
const HEALTH_COLOR = (s: number) =>
  s >= 80 ? 'text-green-400' : s >= 60 ? 'text-blue-400' : s >= 40 ? 'text-yellow-400' : s >= 20 ? 'text-orange-400' : 'text-red-400'
const CONF_COLOR = { high: 'text-green-400', medium: 'text-gold', low: 'text-surface-muted' }

// ── KPI Strip ─────────────────────────────────────────────────────────────────

function KPICard({ label, value, sub, icon: Icon, accent = false, alert = false }: {
  label: string; value: string; sub?: string; icon: any; accent?: boolean; alert?: boolean
}) {
  return (
    <div className={cn('card p-4', accent ? 'border-gold/30 bg-gold/5' : alert ? 'border-red-400/20 bg-red-400/5' : '')}>
      <div className="flex items-center justify-between mb-2">
        <p className="text-xs text-surface-muted uppercase tracking-wider font-medium">{label}</p>
        <Icon size={13} className={accent ? 'text-gold' : alert ? 'text-red-400' : 'text-surface-muted'} />
      </div>
      <p className={cn('text-2xl font-bold tabular-nums', accent ? 'text-gold' : alert ? 'text-red-400' : 'text-white')}>{value}</p>
      {sub && <p className="text-xs text-surface-muted mt-0.5">{sub}</p>}
    </div>
  )
}

// ── AI Narrative Card ─────────────────────────────────────────────────────────

function NarrativeCard({ summary, onBatch, batching, batchResult }: {
  summary: PortfolioSummary; onBatch: () => void; batching: boolean; batchResult: BatchResult | null
}) {
  return (
    <div className="card p-5">
      <div className="flex items-start gap-4">
        <div className="w-10 h-10 rounded-xl bg-gold/10 flex items-center justify-center flex-shrink-0">
          <Brain size={20} className="text-gold" />
        </div>
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-2">
            <h3 className="text-sm font-semibold text-white">Membership Intelligence</h3>
            <span className="text-xs px-2 py-0.5 rounded-full bg-gold/10 text-gold font-medium">Claude</span>
          </div>
          <p className="text-sm text-white/85 leading-relaxed">{summary.ai_narrative}</p>
        </div>
        <button
          onClick={onBatch}
          disabled={batching}
          className="btn-primary flex-shrink-0 text-xs gap-1.5 whitespace-nowrap"
        >
          {batching ? <RefreshCw size={13} className="animate-spin" /> : <Zap size={13} />}
          {batching ? 'Scoring…' : 'Run Batch Score'}
        </button>
      </div>
      {batchResult && (
        <div className="mt-4 pt-4 border-t border-surface-border flex items-center gap-5 text-xs text-surface-muted">
          <span className="flex items-center gap-1"><CheckCircle size={11} className="text-green-400" /> {batchResult.scored} scored</span>
          <span className="flex items-center gap-1"><RefreshCw size={11} className="text-blue-400" /> {batchResult.updated} updated</span>
          <span className="flex items-center gap-1 text-red-400"><AlertTriangle size={11} /> {batchResult.critical} critical</span>
          <span className="flex items-center gap-1 text-orange-400"><AlertTriangle size={11} /> {batchResult.high_risk} high risk</span>
          <span className="ml-auto">{batchResult.duration_ms}ms</span>
        </div>
      )}
    </div>
  )
}

// ── Risk Queue ────────────────────────────────────────────────────────────────

function RiskQueue({ items }: { items: RiskItem[] }) {
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const qc = useQueryClient()
  const [offers, setOffers] = useState<Record<string, RetentionOffer>>({})
  const [generating, setGenerating] = useState<string | null>(null)

  const generateOffer = async (id: string) => {
    if (offers[id]) { setSelectedId(id); return }
    setGenerating(id)
    try {
      const offer = await mbrAI.offer(id)
      setOffers(o => ({ ...o, [id]: offer }))
      setSelectedId(id)
    } finally { setGenerating(null) }
  }

  if (!items.length) return (
    <div className="flex flex-col items-center py-10 gap-2 text-surface-muted">
      <CheckCircle size={28} className="text-green-400/60" />
      <p className="text-sm">No at-risk members — great health across the board</p>
    </div>
  )

  return (
    <div className="space-y-2">
      {items.map(item => {
        const rc = RISK_CFG[item.risk_level as keyof typeof RISK_CFG] || RISK_CFG.low
        const offer = offers[item.member_id]
        const isOpen = selectedId === item.member_id

        return (
          <div key={item.member_id} className={cn('rounded-xl border transition-all', rc.bg)}>
            <div className="flex items-center gap-3 p-3 cursor-pointer" onClick={() => setSelectedId(isOpen ? null : item.member_id)}>
              {/* Churn bar */}
              <div className="w-1 h-10 rounded-full bg-navy-500 flex-shrink-0 overflow-hidden">
                <div className={cn('w-full rounded-full', rc.bar)} style={{ height: `${item.churn_score * 100}%`, marginTop: `${(1 - item.churn_score) * 100}%` }} />
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <p className="text-sm font-semibold text-white truncate">{item.name}</p>
                  <span className={cn('text-xs font-medium', TIER_COLOR[item.tier] || 'text-surface-muted')}>
                    {TIER_LABELS[item.tier] || item.tier}
                  </span>
                </div>
                <p className="text-xs text-surface-muted truncate">{item.key_signal}</p>
              </div>
              <div className="text-right flex-shrink-0 hidden sm:block">
                <p className={cn('text-xs font-bold tabular-nums', rc.color)}>{(item.churn_score * 100).toFixed(0)}%</p>
                <p className="text-xs text-surface-muted">{item.days_since_visit}d ago</p>
              </div>
              <div className="text-right flex-shrink-0">
                <p className="text-xs text-white font-medium">{fmt(item.est_monthly_value)}<span className="text-surface-muted">/mo</span></p>
                <span className={cn('text-xs font-medium capitalize', rc.color)}>{item.risk_level}</span>
              </div>
              <ChevronRight size={14} className={cn('text-surface-muted transition-transform flex-shrink-0', isOpen && 'rotate-90')} />
            </div>

            {isOpen && (
              <div className="px-5 pb-4 pt-1 border-t border-white/5 space-y-3">
                <div className="grid grid-cols-3 gap-2 text-xs">
                  <div><p className="text-surface-muted">Health</p><p className={cn('font-bold', HEALTH_COLOR(item.health_score))}>{item.health_score}</p></div>
                  <div><p className="text-surface-muted">Action</p><p className="text-white">{item.recommended_action}</p></div>
                  <div><p className="text-surface-muted">Email</p><p className="text-white truncate">{item.email}</p></div>
                </div>
                {offer ? (
                  <div className="rounded-lg bg-navy-500 border border-surface-border p-4 space-y-2">
                    <div className="flex items-center gap-2">
                      <Sparkles size={13} className="text-gold" />
                      <span className="text-xs font-semibold text-gold uppercase tracking-wide">AI Retention Offer</span>
                      <span className="text-xs text-surface-muted ml-auto capitalize">{offer.offer_type}</span>
                    </div>
                    <p className="text-base font-bold text-white">{offer.headline}</p>
                    <p className="text-sm text-white/80 leading-relaxed">{offer.body}</p>
                    <div className="flex items-center gap-3 pt-1">
                      <span className="btn-primary text-xs py-1.5">{offer.cta}</span>
                      <span className="text-xs text-yellow-400 italic">{offer.urgency}</span>
                    </div>
                  </div>
                ) : (
                  <button onClick={() => generateOffer(item.member_id)} disabled={generating === item.member_id}
                    className="btn-secondary w-full text-xs gap-2">
                    {generating === item.member_id ? <RefreshCw size={12} className="animate-spin" /> : <Brain size={12} />}
                    {generating === item.member_id ? 'Claude generating offer…' : 'Generate AI Retention Offer'}
                  </button>
                )}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}

// ── Upgrade Radar ─────────────────────────────────────────────────────────────

function UpgradeRadar({ candidates }: { candidates: UpgradeCandidate[] }) {
  if (!candidates.length) return (
    <div className="text-center py-8 text-surface-muted text-sm">No upgrade candidates at current thresholds</div>
  )
  return (
    <div className="space-y-2">
      {candidates.map(c => {
        const conf = CONF_COLOR[c.confidence as keyof typeof CONF_COLOR] || 'text-surface-muted'
        return (
          <div key={c.member_id} className="flex items-center gap-3 p-3 rounded-xl bg-navy-500 border border-surface-border hover:border-gold/30 transition-colors">
            <ArrowUpRight size={16} className="text-gold flex-shrink-0" />
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold text-white truncate">{c.name}</p>
              <p className="text-xs text-surface-muted">{c.visits_per_month} visits/mo · {c.tenure_months}mo tenure</p>
            </div>
            <div className="flex items-center gap-2 flex-shrink-0">
              <span className={cn('text-xs', TIER_COLOR[c.current_tier] || 'text-surface-muted')}>
                {TIER_LABELS[c.current_tier] || c.current_tier}
              </span>
              <ChevronRight size={12} className="text-surface-muted" />
              <span className={cn('text-xs font-semibold', TIER_COLOR[c.target_tier] || 'text-gold')}>
                {TIER_LABELS[c.target_tier] || c.target_tier}
              </span>
            </div>
            <div className="text-right flex-shrink-0">
              <p className="text-xs font-bold text-green-400">+{fmt(c.upgrade_delta)}<span className="text-surface-muted">/mo</span></p>
              <p className={cn('text-xs', conf)}>{c.confidence} conf.</p>
            </div>
          </div>
        )
      })}
    </div>
  )
}

// ── Win-Back Panel ────────────────────────────────────────────────────────────

function WinBackPanel({ members }: { members: WinBackMember[] }) {
  if (!members.length) return (
    <div className="flex flex-col items-center py-8 gap-2 text-surface-muted">
      <UserCheck size={24} className="text-green-400/60" />
      <p className="text-sm">No members in win-back window</p>
    </div>
  )
  return (
    <div className="space-y-2">
      {members.map(m => (
        <div key={m.member_id} className="p-3 rounded-xl bg-navy-500 border border-surface-border">
          <div className="flex items-start justify-between gap-3 mb-2">
            <div>
              <div className="flex items-center gap-2">
                <p className="text-sm font-semibold text-white">{m.name}</p>
                <span className={cn('text-xs', TIER_COLOR[m.tier] || '')}>{TIER_LABELS[m.tier] || m.tier}</span>
              </div>
              <p className="text-xs text-surface-muted">{m.email}</p>
            </div>
            <div className="text-right flex-shrink-0">
              <p className="text-xs font-bold text-orange-400">{m.days_inactive}d inactive</p>
              <p className="text-xs text-surface-muted">{m.total_visits} lifetime visits</p>
            </div>
          </div>
          <div className="rounded-lg bg-gold/5 border border-gold/15 px-3 py-2">
            <p className="text-xs font-semibold text-gold mb-0.5">{m.win_back_strategy}</p>
            <p className="text-xs text-white/80 italic">"{m.offer_hook}"</p>
          </div>
        </div>
      ))}
    </div>
  )
}

// ── LTV Table ─────────────────────────────────────────────────────────────────

function LTVTable({ data }: { data: LTVForecast[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-surface-border">
            {['Member', 'Tier', 'Current LTV', '12m Forecast', '24m Forecast', 'Churn %', 'Confidence'].map(h => (
              <th key={h} className="text-left pb-2 pr-4 text-surface-muted font-medium uppercase tracking-wide">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-surface-border/50">
          {data.slice(0, 20).map(r => (
            <tr key={r.member_id} className="hover:bg-navy-500/30 transition-colors">
              <td className="py-2 pr-4 font-medium text-white">{r.name}</td>
              <td className="py-2 pr-4"><span className={cn('font-medium', TIER_COLOR[r.tier] || '')}>{TIER_LABELS[r.tier] || r.tier}</span></td>
              <td className="py-2 pr-4 tabular-nums text-surface-muted">{fmt(r.current_ltv)}</td>
              <td className="py-2 pr-4 tabular-nums font-semibold text-white">{fmt(r.predicted_ltv_12m)}</td>
              <td className="py-2 pr-4 tabular-nums text-surface-muted">{fmt(r.predicted_ltv_24m)}</td>
              <td className="py-2 pr-4 tabular-nums">
                <span className={r.churn_probability >= 0.6 ? 'text-red-400' : r.churn_probability >= 0.35 ? 'text-yellow-400' : 'text-green-400'}>
                  {(r.churn_probability * 100).toFixed(0)}%
                </span>
              </td>
              <td className="py-2"><span className={cn('font-medium', CONF_COLOR[r.confidence as keyof typeof CONF_COLOR] || '')}>{r.confidence}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// ── Cohort Heatmap ────────────────────────────────────────────────────────────

function CohortTable({ rows }: { rows: CohortRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-surface-border">
            {['Cohort', 'Tier', 'Enrolled', 'Active 90d', 'Retention', 'Avg LTV', 'Avg Churn'].map(h => (
              <th key={h} className="text-left pb-2 pr-4 text-surface-muted font-medium uppercase tracking-wide">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-surface-border/50">
          {rows.map((r, i) => {
            const retPct = r.retention_pct
            const retColor = retPct >= 80 ? 'text-green-400' : retPct >= 60 ? 'text-gold' : retPct >= 40 ? 'text-yellow-400' : 'text-red-400'
            return (
              <tr key={i} className="hover:bg-navy-500/30 transition-colors">
                <td className="py-2 pr-4 font-mono text-white">{r.cohort}</td>
                <td className="py-2 pr-4"><span className={cn(TIER_COLOR[r.tier] || '', 'font-medium')}>{TIER_LABELS[r.tier] || r.tier}</span></td>
                <td className="py-2 pr-4 tabular-nums text-surface-muted">{r.enrolled}</td>
                <td className="py-2 pr-4 tabular-nums text-white font-semibold">{r.active_90d}</td>
                <td className="py-2 pr-4">
                  <div className="flex items-center gap-2">
                    <div className="w-16 h-1.5 bg-navy-500 rounded-full overflow-hidden">
                      <div className={cn('h-full rounded-full', retPct >= 80 ? 'bg-green-400' : retPct >= 60 ? 'bg-gold' : 'bg-red-400')}
                        style={{ width: `${retPct}%` }} />
                    </div>
                    <span className={cn('tabular-nums font-bold', retColor)}>{retPct.toFixed(0)}%</span>
                  </div>
                </td>
                <td className="py-2 pr-4 tabular-nums text-surface-muted">{fmt(r.avg_ltv)}</td>
                <td className="py-2">
                  {r.avg_churn_score != null
                    ? <span className={r.avg_churn_score >= 0.6 ? 'text-red-400' : r.avg_churn_score >= 0.35 ? 'text-yellow-400' : 'text-green-400'}>
                        {(r.avg_churn_score * 100).toFixed(0)}%
                      </span>
                    : <span className="text-surface-muted">—</span>
                  }
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

// ── Campaign Builder ──────────────────────────────────────────────────────────

function CampaignBuilder() {
  const [segment, setSegment] = useState('at_risk')
  const [tone, setTone] = useState('warm')
  const [channel, setChannel] = useState<'email' | 'sms' | 'push'>('email')
  const [generating, setGenerating] = useState(false)
  const [result, setResult] = useState<CampaignCopy | null>(null)

  const SEGMENTS = [
    { value: 'champion',  label: 'Champions',    icon: Star   },
    { value: 'at_risk',   label: 'At Risk',       icon: AlertTriangle },
    { value: 'lapsed',    label: 'Lapsed',        icon: UserX  },
    { value: 'new',       label: 'New Members',  icon: UserCheck },
    { value: 'upgrade',   label: 'Upgrade Ready', icon: ArrowUpRight },
  ]
  const TONES = ['warm', 'urgent', 'exclusive', 'friendly']

  const generate = async () => {
    setGenerating(true)
    try {
      setResult(await mbrAI.campaign({ segment, tone, include_offer: true }))
    } finally { setGenerating(false) }
  }

  const channelContent = result ? {
    email: { label: 'Email', content: `Subject: ${result.subject}\nPreview: ${result.preview}\n\n${result.body_html.replace(/<[^>]+>/g, '')}` },
    sms:   { label: 'SMS',   content: result.sms_text },
    push:  { label: 'Push',  content: `${result.push_title}\n${result.push_body}` },
  }[channel] : null

  return (
    <div className="space-y-5">
      {/* Config */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <p className="text-xs text-surface-muted uppercase tracking-wide font-medium mb-2">Segment</p>
          <div className="grid grid-cols-1 gap-1.5">
            {SEGMENTS.map(({ value, label, icon: Icon }) => (
              <button key={value} onClick={() => setSegment(value)}
                className={cn('flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors text-left',
                  segment === value ? 'bg-gold text-navy-dark font-semibold' : 'bg-navy-500 border border-surface-border text-white hover:border-gold/30')}>
                <Icon size={13} />{label}
              </button>
            ))}
          </div>
        </div>
        <div>
          <p className="text-xs text-surface-muted uppercase tracking-wide font-medium mb-2">Tone</p>
          <div className="grid grid-cols-2 gap-1.5">
            {TONES.map(t => (
              <button key={t} onClick={() => setTone(t)}
                className={cn('px-3 py-2 rounded-lg text-sm capitalize transition-colors',
                  tone === t ? 'bg-gold text-navy-dark font-semibold' : 'bg-navy-500 border border-surface-border text-white hover:border-gold/30')}>
                {t}
              </button>
            ))}
          </div>
        </div>
      </div>

      <button onClick={generate} disabled={generating}
        className="btn-primary w-full gap-2 py-3">
        {generating ? <><RefreshCw size={15} className="animate-spin" />Claude generating campaign…</> : <><Brain size={15} />Generate Campaign Copy</>}
      </button>

      {result && (
        <div className="space-y-3 animate-slide-up">
          {/* Channel tabs */}
          <div className="flex gap-1 bg-navy-500 rounded-lg p-1">
            {(['email', 'sms', 'push'] as const).map(c => (
              <button key={c} onClick={() => setChannel(c)}
                className={cn('flex-1 py-1.5 rounded-md text-xs font-medium uppercase tracking-wide transition-colors',
                  channel === c ? 'bg-gold text-navy-dark' : 'text-surface-muted hover:text-white')}>
                {c}
              </button>
            ))}
          </div>

          <div className="card-raised p-4">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <Sparkles size={13} className="text-gold" />
                <span className="text-xs font-semibold text-gold uppercase tracking-wide">
                  {channelContent?.label} · {SEGMENTS.find(s => s.value === segment)?.label}
                </span>
              </div>
              <span className="text-xs text-surface-muted">{new Date(result.generated_at).toLocaleTimeString()}</span>
            </div>
            <pre className="text-xs text-white/85 whitespace-pre-wrap leading-relaxed font-sans">
              {channelContent?.content}
            </pre>
          </div>
        </div>
      )}
    </div>
  )
}

// ── Tab content sections ──────────────────────────────────────────────────────

const TABS = [
  { key: 'risk',     label: 'Risk Queue',    icon: AlertTriangle },
  { key: 'upgrade',  label: 'Upgrade Radar', icon: ArrowUpRight  },
  { key: 'winback',  label: 'Win-Back',      icon: Heart         },
  { key: 'ltv',      label: 'LTV Forecast',  icon: TrendingUp    },
  { key: 'cohort',   label: 'Cohorts',       icon: BarChart2     },
  { key: 'campaign', label: 'Campaigns',     icon: Send          },
]

// ── Main Page ─────────────────────────────────────────────────────────────────

export default function MembershipAIPage() {
  const [tab, setTab] = useState('risk')
  const [batchResult, setBatchResult] = useState<BatchResult | null>(null)
  const [batching, setBatching] = useState(false)
  const qc = useQueryClient()

  const { data: summary } = useQuery({ queryKey: ['mbr-summary'], queryFn: mbrAI.summary })
  const { data: riskQueue } = useQuery({ queryKey: ['mbr-risk'], queryFn: mbrAI.riskQueue, enabled: tab === 'risk' })
  const { data: upgrades } = useQuery({ queryKey: ['mbr-upgrade'], queryFn: mbrAI.upgradeRadar, enabled: tab === 'upgrade' })
  const { data: winBack } = useQuery({ queryKey: ['mbr-winback'], queryFn: mbrAI.winBack, enabled: tab === 'winback' })
  const { data: ltv } = useQuery({ queryKey: ['mbr-ltv'], queryFn: mbrAI.ltvForecast, enabled: tab === 'ltv' })
  const { data: cohort } = useQuery({ queryKey: ['mbr-cohort'], queryFn: mbrAI.cohort, enabled: tab === 'cohort' })

  const runBatch = async () => {
    setBatching(true)
    try {
      const r = await mbrAI.batchScore()
      setBatchResult(r)
      qc.invalidateQueries({ queryKey: ['mbr-summary'] })
      qc.invalidateQueries({ queryKey: ['mbr-risk'] })
    } finally { setBatching(false) }
  }

  return (
    <div className="flex flex-col min-h-full">
      {/* Header */}
      <div className="px-6 pt-6 pb-4 border-b border-surface-border">
        <div className="flex items-center justify-between mb-5">
          <div>
            <h1 className="text-2xl font-bold text-white flex items-center gap-2">
              <Users size={22} className="text-gold" /> Membership AI
            </h1>
            <p className="text-sm text-surface-muted mt-0.5">
              Churn prediction · LTV modeling · Retention offers · Cohort analytics · Campaign generation
            </p>
          </div>
        </div>

        {summary && (
          <div className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-8 gap-3">
            <KPICard label="Active"     value={String(summary.total_active)}           icon={Users}       />
            <KPICard label="MRR"        value={fmt(summary.mrr)}                        icon={DollarSign}  accent />
            <KPICard label="ARR"        value={fmt(summary.arr)}                        icon={TrendingUp}  accent />
            <KPICard label="Avg Health" value={`${summary.avg_health_score}`}           icon={Activity}    />
            <KPICard label="Champions"  value={String(summary.champion_count)}          icon={Star}        />
            <KPICard label="At Risk"    value={String(summary.at_risk_count + summary.critical_count)} icon={AlertTriangle} alert />
            <KPICard label="Lapsed"     value={String(summary.lapsed_count)}            icon={UserX}       alert />
            <KPICard label="Win-Back $" value={fmt(summary.winback_pipeline)}           icon={Heart}       />
          </div>
        )}
      </div>

      {/* Body */}
      <div className="flex-1 p-6 space-y-5">
        {/* AI Narrative */}
        {summary && (
          <NarrativeCard
            summary={summary}
            onBatch={runBatch}
            batching={batching}
            batchResult={batchResult}
          />
        )}

        {/* Tab panel */}
        <div className="card overflow-hidden">
          {/* Tabs */}
          <div className="flex border-b border-surface-border overflow-x-auto">
            {TABS.map(({ key, label, icon: Icon }) => (
              <button key={key} onClick={() => setTab(key)}
                className={cn(
                  'flex items-center gap-2 px-5 py-3 text-xs font-semibold uppercase tracking-wide whitespace-nowrap transition-colors',
                  tab === key ? 'text-gold border-b-2 border-gold' : 'text-surface-muted hover:text-white border-b-2 border-transparent'
                )}>
                <Icon size={13} />{label}
              </button>
            ))}
          </div>

          {/* Tab content */}
          <div className="p-5">
            {tab === 'risk' && (
              riskQueue
                ? <RiskQueue items={riskQueue} />
                : <div className="flex items-center justify-center py-10 gap-2 text-surface-muted"><RefreshCw size={16} className="animate-spin" /><span>Loading risk queue…</span></div>
            )}
            {tab === 'upgrade' && (
              upgrades
                ? <UpgradeRadar candidates={upgrades} />
                : <div className="flex items-center justify-center py-10 gap-2 text-surface-muted"><RefreshCw size={16} className="animate-spin" /></div>
            )}
            {tab === 'winback' && (
              winBack
                ? <WinBackPanel members={winBack} />
                : <div className="flex items-center justify-center py-10 gap-2 text-surface-muted"><RefreshCw size={16} className="animate-spin" /></div>
            )}
            {tab === 'ltv' && (
              ltv
                ? <LTVTable data={ltv} />
                : <div className="flex items-center justify-center py-10 gap-2 text-surface-muted"><RefreshCw size={16} className="animate-spin" /></div>
            )}
            {tab === 'cohort' && (
              cohort
                ? <CohortTable rows={cohort} />
                : <div className="flex items-center justify-center py-10 gap-2 text-surface-muted"><RefreshCw size={16} className="animate-spin" /></div>
            )}
            {tab === 'campaign' && <CampaignBuilder />}
          </div>
        </div>
      </div>
    </div>
  )
}
